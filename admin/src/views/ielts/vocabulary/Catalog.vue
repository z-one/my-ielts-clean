<template>
  <section class="page-card">
    <h1>章节与分组</h1><p class="page-description">排序数字越小越靠前；改名保留词条ID。音频填写 public/vocabulary 下已有资源的相对文件名。</p>
    <el-tabs v-model="tab">
      <el-tab-pane label="公共章节" name="chapters">
        <div class="toolbar"><el-button type="primary" @click="openChapter()">新增章节</el-button><el-button @click="loadChapters">刷新</el-button></div>
        <el-table :data="chapterRows" v-loading="chapterLoading" stripe>
          <el-table-column prop="source" label="来源" width="100" /><el-table-column prop="chapter_name" label="章节名" min-width="180" /><el-table-column prop="label" label="显示名称" min-width="160" />
          <el-table-column prop="audio" label="音频资源" min-width="200" /><el-table-column prop="sort_order" label="排序" width="90" /><el-table-column prop="word_count" label="词数" width="80" /><el-table-column prop="group_count" label="有效组数" width="100" />
          <el-table-column label="操作" width="200"><template #default="{row}"><el-button link @click="showGroups(row)">分组</el-button><el-button link @click="openChapter(row)">编辑</el-button><el-button link type="danger" @click="removeChapter(row)">删除</el-button></template></el-table-column>
        </el-table>
        <Pagination :total="chapterTotal" v-model:page="chapterPage" v-model:limit="chapterLimit" @pagination="loadChapters" />
        <el-alert v-if="chapterFailed" title="目录加载失败，请重试" type="error" />
      </el-tab-pane>
      <el-tab-pane label="分组维护" name="groups">
        <form class="toolbar" @submit.prevent="searchGroups">
          <el-select v-model="scope.source" style="width:140px"><el-option label="系统词" value="system" /><el-option label="有道词" value="youdao" /><el-option label="个人词" value="custom" /></el-select>
          <el-input v-model="scope.chapter" placeholder="章节名称" style="width:240px" required maxlength="100" />
          <el-input-number v-if="scope.source === 'custom'" v-model="scope.owner" :min="1" aria-label="用户ID" />
          <el-button native-type="submit">查询分组</el-button><el-button type="primary" @click="openGroup()">新增分组</el-button>
        </form>
        <el-table :data="groupRows" v-loading="groupLoading" stripe>
          <el-table-column prop="group_name" label="分组名称（空表示默认组）" min-width="240" /><el-table-column prop="sort_order" label="排序" /><el-table-column prop="word_count" label="词数" />
          <el-table-column label="操作"><template #default="{row}"><el-button link @click="openGroup(row)">编辑</el-button><el-button link type="danger" @click="removeGroup(row)">删除</el-button></template></el-table-column>
        </el-table>
        <Pagination :total="groupTotal" v-model:page="groupPage" v-model:limit="groupLimit" @pagination="loadGroups" />
        <el-alert v-if="groupFailed" title="分组加载失败，请检查章节和用户ID" type="error" />
      </el-tab-pane>
    </el-tabs>
    <el-dialog v-model="chapterVisible" title="章节配置" width="min(620px,94vw)" :close-on-click-modal="false">
      <el-form label-width="100px" @submit.prevent="saveChapter">
        <el-form-item label="来源"><el-select v-model="chapterForm.source" :disabled="!!chapterId"><el-option label="系统词" value="system" /><el-option label="有道词" value="youdao" /></el-select></el-form-item>
        <el-form-item label="章节名"><el-input v-model="chapterForm.chapter_name" maxlength="100" required /></el-form-item><el-form-item label="显示名称"><el-input v-model="chapterForm.label" maxlength="100" required /></el-form-item>
        <el-form-item label="音频文件名"><el-input v-model="chapterForm.audio" maxlength="255" placeholder="例如 chapter01.mp3" /></el-form-item>
        <el-form-item label="排序"><el-input-number v-model="chapterForm.sort_order" :min="0" :max="1000000" /></el-form-item>
        <el-button type="primary" native-type="submit" :loading="saving">保存</el-button>
      </el-form>
    </el-dialog>
    <el-dialog v-model="groupVisible" title="分组配置" width="min(520px,94vw)" :close-on-click-modal="false">
      <el-form label-width="100px" @submit.prevent="saveGroup">
        <el-form-item label="章节">{{ groupForm.chapter_name }}</el-form-item><el-form-item label="归属用户">{{ groupForm.owner_id || '公共' }}</el-form-item>
        <el-form-item label="分组名"><el-input v-model="groupForm.group_name" maxlength="100" /></el-form-item>
        <el-form-item label="排序"><el-input-number v-model="groupForm.sort_order" :min="0" :max="1000000" /></el-form-item>
        <el-button native-type="submit" type="primary" :loading="saving">保存</el-button>
      </el-form>
    </el-dialog>
  </section>
</template>
<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { request, queryString } from '@/utils/request'
import { useTable } from '@/composables/useTable'
import Pagination from '@/components/Pagination/index.vue'
const tab=ref('chapters'), saving=ref(false)
const scope=reactive({source:'system',chapter:'',owner:1})
const {rows:chapterRows,total:chapterTotal,page:chapterPage,limit:chapterLimit,loading:chapterLoading,failed:chapterFailed,load:loadChapters}=useTable('/vocabulary/chapters')
const {rows:groupRows,total:groupTotal,page:groupPage,limit:groupLimit,loading:groupLoading,failed:groupFailed,load:fetchGroups,search:searchGroupRows}=useTable('/vocabulary/groups',()=>({source:scope.source,chapter:scope.chapter,owner:scope.source==='custom'?scope.owner:0}))
const chapterVisible=ref(false), groupVisible=ref(false), chapterId=ref<number|null>(null), groupEditing=ref(false)
const chapterForm=ref<any>({}), groupForm=ref<any>({})
onMounted(loadChapters)
function loadGroups(){if(scope.chapter.trim())return fetchGroups()}
function searchGroups(){if(scope.chapter.trim())return searchGroupRows()}
function showGroups(row:any){Object.assign(scope,{source:row.source,chapter:row.chapter_name});tab.value='groups';searchGroups()}
function openChapter(row?:any){chapterId.value=row?.id||null;chapterForm.value=row?{...row}:{source:'system',chapter_name:'',label:'',audio:'',sort_order:0};chapterVisible.value=true}
function openGroup(row?:any){
  if(!scope.chapter.trim()){ElMessage.warning('请先填写章节');return}
  groupEditing.value=!!row
  groupForm.value=row?{...row,old_group_name:row.group_name}:{source:scope.source,owner_id:scope.source==='custom'?scope.owner:0,chapter_name:scope.chapter,group_name:'',sort_order:0}
  groupVisible.value=true
}
async function saveChapter(){
  if(saving.value)return;saving.value=true
  try{await request(chapterId.value?`/vocabulary/chapters/${chapterId.value}`:'/vocabulary/chapters',{method:chapterId.value?'PUT':'POST',body:JSON.stringify(chapterForm.value)});chapterVisible.value=false;await loadChapters();ElMessage.success('章节已保存')}catch{}finally{saving.value=false}
}
async function saveGroup(){
  if(saving.value)return;saving.value=true
  try{await request('/vocabulary/groups',{method:groupEditing.value?'PUT':'POST',body:JSON.stringify(groupForm.value)});groupVisible.value=false;await loadGroups();ElMessage.success('分组已保存')}catch{}finally{saving.value=false}
}
async function removeChapter(row:any){
  try{await ElMessageBox.confirm(`删除章节「${row.chapter_name}」及其中所有词条和相关进度？请先导出备份。`,'删除章节',{type:'warning'})}catch{return}
  try{await request(`/vocabulary/chapters/${row.id}?cascade=true`,{method:'DELETE'});await loadChapters()}catch{}
}
async function removeGroup(row:any){
  try{await ElMessageBox.confirm(`删除分组「${row.group_name || '默认组'}」及其中所有词条和相关进度？`,'删除分组',{type:'warning'})}catch{return}
  try{await request('/vocabulary/groups?'+queryString({source:row.source,chapter:row.chapter_name,owner:row.owner_id,group:row.group_name,cascade:'true'}),{method:'DELETE'});await loadGroups()}catch{}
}
</script>
