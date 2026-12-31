<template>
  <section class="page-card">
    <h1>词库导入与导出</h1><p class="page-description">支持JSON、CSV、原有静态 vocabulary.js 数据和有道raw/cleaned JSON。文件不超过8MB、每次最多10000条；不执行上传的代码。</p>
    <el-tabs v-model="tab">
      <el-tab-pane label="导入" name="import">
        <el-form label-width="120px" style="max-width:720px" @submit.prevent="preview">
          <el-form-item label="文件格式"><el-select v-model="form.format" @change="invalidate"><el-option label="JSON / 有道JSON" value="json" /><el-option label="CSV" value="csv" /><el-option label="项目 vocabulary.js" value="static-js" /></el-select></el-form-item>
          <el-form-item label="数据文件"><input type="file" accept=".json,.csv,.js" aria-label="导入词库文件" @change="readFile" /></el-form-item>
          <el-form-item label="默认来源"><el-select v-model="form.source" @change="invalidate"><el-option label="系统词" value="system" /><el-option label="有道词" value="youdao" /><el-option label="个人词" value="custom" /></el-select></el-form-item>
          <el-form-item label="默认用户ID"><el-input-number v-model="form.owner" :min="1" @change="invalidate" /><span>个人词需要有效用户ID</span></el-form-item>
          <el-form-item label="默认章节"><el-input v-model="form.chapter_name" maxlength="100" required @input="invalidate" /></el-form-item>
          <el-form-item label="默认分组"><el-input v-model="form.group_name" maxlength="100" @input="invalidate" /></el-form-item>
          <el-form-item label="有道分章条数"><el-input-number v-model="form.chunk_size" :min="0" :max="10000" @change="invalidate" /><span>仅raw格式，0表示不分章</span></el-form-item>
          <el-form-item label="重复词处理"><el-switch v-model="form.overwrite" active-text="更新相同归属、来源、章节、主词的记录" inactive-text="跳过重复" @change="invalidate" /></el-form-item>
          <el-form-item><el-button native-type="submit" :loading="busy">校验与预览</el-button></el-form-item>
        </el-form>
        <el-alert v-if="summary" type="info" :closable="false" :title="`共${summary.total}条：新增${summary.created}、更新${summary.updated}、跳过${summary.skipped}；章节${summary.chapters}、分组${summary.groups}`" />
        <el-button v-if="summary" type="primary" :loading="busy" style="margin-top:20px" @click="commit">确认导入</el-button>
        <p class="page-description">预览不写数据库；确认时重新校验并在一个事务中提交。重名匹配不删除其他词条，也不清空整库。</p>
      </el-tab-pane>
      <el-tab-pane label="导出与模板" name="export">
        <el-form label-width="120px" style="max-width:620px" @submit.prevent="download">
          <el-form-item label="格式"><el-select v-model="exportForm.format"><el-option label="JSON（含章节/分组，可回导）" value="json" /><el-option label="CSV（表格查看）" value="csv" /></el-select></el-form-item>
          <el-form-item label="来源"><el-select v-model="exportForm.source" clearable placeholder="全部"><el-option label="系统词" value="system" /><el-option label="有道词" value="youdao" /><el-option label="个人词" value="custom" /></el-select></el-form-item>
          <el-form-item label="章节"><el-input v-model="exportForm.chapter" maxlength="100" placeholder="可留空" /></el-form-item>
          <el-form-item label="用户ID"><el-input v-model="exportForm.owner" placeholder="可留空" /></el-form-item>
          <el-button type="primary" native-type="submit" :loading="busy">导出下载</el-button><el-button @click="template">下载JSON模板</el-button>
        </el-form>
        <p class="page-description">导出最多10000条，超出请筛选。个人数据只由管理员导出；CSV会防护公式注入，精确备份和回导请用JSON。</p>
      </el-tab-pane>
    </el-tabs>
  </section>
</template>
<script setup lang="ts">
import { ref, reactive } from 'vue'
import { ElMessage,ElMessageBox } from 'element-plus'
import { request,queryString } from '@/utils/request'
import { getToken } from '@/utils/auth'
const tab=ref('import'), busy=ref(false), summary=ref<any>(null)
const form=reactive({format:'json',source:'system',owner:1,chapter_name:'导入词库',group_name:'导入分组',chunk_size:200,overwrite:false,content:''})
const exportForm=reactive({format:'json',source:'',chapter:'',owner:''})
let revision=0
function invalidate(){revision++;summary.value=null}
async function readFile(event:Event){
  invalidate();form.content=''
  const file=(event.target as HTMLInputElement).files?.[0]
  if(!file)return
  if(file.size>8*1024*1024){ElMessage.error('文件不能超过8MB');return}
  const current=revision
  const text=await file.text()
  if(current===revision)form.content=text
}
async function preview(){
  if(busy.value||!form.content){ElMessage.warning('请先选择数据文件');return}
  busy.value=true;const current=revision
  try{const response=await request('/vocabulary/import',{method:'POST',body:JSON.stringify({...form,preview:true})});if(current===revision)summary.value=response.data}catch{}finally{busy.value=false}
}
async function commit(){
  if(busy.value||!summary.value)return
  const current=revision
  try{await ElMessageBox.confirm('确认将预览的数据写入词库？更新模式会修改匹配词条。','确认导入',{type:'warning'})}catch{return}
  if(current!==revision){ElMessage.warning('配置已变化，请重新预览');return}
  busy.value=true
  try{const response=await request('/vocabulary/import',{method:'POST',body:JSON.stringify({...form,preview:false})});ElMessage.success(`完成：新增${response.data.created}，更新${response.data.updated}，跳过${response.data.skipped}`);invalidate()}catch{}finally{busy.value=false}
}
function saveBlob(blob:Blob,filename:string){const url=URL.createObjectURL(blob);const anchor=document.createElement('a');anchor.href=url;anchor.download=filename;anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
async function download(){
  if(busy.value)return;busy.value=true
  try{const query=queryString({format:exportForm.format,source:exportForm.source,chapter:exportForm.chapter,...(exportForm.owner?{owner:exportForm.owner}:{})});const response=await fetch('/api/admin/vocabulary/export?'+query,{headers:{Authorization:`Bearer ${getToken()}`}});if(!response.ok){const error=await response.json();throw new Error(typeof error.detail==='string'?error.detail:'导出失败')}saveBlob(await response.blob(),'vocabulary.'+exportForm.format)}catch(error:any){ElMessage.error(error.message)}finally{busy.value=false}
}
function template(){saveBlob(new Blob([JSON.stringify({words:[{source:'system',chapter_name:'示例章节',group_name:'示例分组',word:['example'],meaning:'示例',sort_order:0}],chapters:[{source:'system',chapter_name:'示例章节',label:'示例章节',audio:'',sort_order:0}]},null,2)],{type:'application/json'}),'vocabulary-template.json')}
</script>
