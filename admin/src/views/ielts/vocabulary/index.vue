<template>
  <section class="page-card">
    <h1>词条管理</h1><p class="page-description">管理公共词和个人自定义词。管理员操作不消耗用户每天10次的个人维护额度。</p>
    <div class="toolbar"><router-link to="/ielts/catalog"><el-button>章节与分组</el-button></router-link><router-link to="/ielts/vocabulary-stats"><el-button>章节词量统计</el-button></router-link><router-link to="/ielts/transfer"><el-button>导入与导出</el-button></router-link></div>
    <form class="toolbar" @submit.prevent="search">
      <el-input v-model="keyword" placeholder="单词 / 释义" style="width:220px" maxlength="100" />
      <el-select v-model="source" placeholder="全部来源" clearable style="width:140px" @change="onSourceChange"><el-option label="系统词" value="system" /><el-option label="有道词" value="youdao" /><el-option label="个人词" value="custom" /></el-select>
      <el-select v-model="chapter" placeholder="全部章节（按来源联动）" clearable filterable style="width:280px"
        placement="bottom-start" :popper-options="chapterPopperOptions" popper-class="chapter-select-popper" @change="search">
        <el-option v-for="opt in filteredChapters" :key="opt.source + ':' + opt.chapter_name" :label="chapterLabel(opt)" :value="opt.chapter_name" />
      </el-select>
      <el-input v-model="owner" placeholder="归属用户ID（可选）" style="width:180px" />
      <el-button native-type="submit">搜索</el-button><el-button type="primary" @click="open()">新增词条</el-button>
      <el-button type="danger" :disabled="!selected.length || deleting" @click="batchRemove">批量删除（{{ selected.length }}）</el-button>
    </form>
    <el-alert v-if="failed" title="加载失败，请重新搜索" type="error" />
    <el-table :data="rows" v-loading="loading" stripe @selection-change="selected = $event.map((row:any) => row.id)">
      <el-table-column type="selection" width="45" />
      <el-table-column prop="id" label="ID" width="80" /><el-table-column label="单词" min-width="160"><template #default="{row}">{{ row.word.join(' / ') }}</template></el-table-column>
      <el-table-column prop="meaning" label="释义" min-width="180" /><el-table-column prop="chapter_name" label="章节" min-width="180" /><el-table-column prop="source" label="来源" width="100" />
      <el-table-column prop="user_id" label="用户ID" width="90" /><el-table-column prop="sort_order" label="组内排序" width="100" />
      <el-table-column label="操作" width="150"><template #default="{row}"><el-button link type="primary" @click="open(row)">编辑</el-button><el-button link type="danger" @click="remove(row.id)">删除</el-button></template></el-table-column>
    </el-table>
    <Pagination :total="total" v-model:page="page" v-model:limit="limit" @pagination="load" />
    <el-dialog v-model="visible" :title="editing ? '编辑词条' : '新增词条'" width="min(640px,94vw)" :close-on-click-modal="false">
      <el-form label-width="90px" @submit.prevent="save">
        <el-form-item label="来源"><el-select v-model="form.source"><el-option label="系统词" value="system" /><el-option label="有道词" value="youdao" /><el-option label="个人词" value="custom" /></el-select></el-form-item>
        <el-form-item v-if="form.source === 'custom'" label="归属用户ID"><el-input-number v-model="form.user_id" :min="1" :disabled="!!editing" /></el-form-item>
        <el-form-item label="章节"><el-input v-model="form.chapter_name" required maxlength="100" /></el-form-item>
        <el-form-item label="分组"><el-input v-model="form.group_name" maxlength="100" /></el-form-item>
        <el-form-item label="单词变体"><el-input v-model="variants" required placeholder="多个变体用英文逗号分隔" /></el-form-item>
        <el-form-item label="组内排序"><el-input-number v-model="form.sort_order" :min="0" :max="1000000" /></el-form-item>
        <el-form-item v-for="field in fields" :key="field.key" :label="field.label"><el-input v-model="form[field.key]" :type="field.key === 'pos' ? 'text' : 'textarea'" /></el-form-item>
        <el-button native-type="submit" type="primary" :loading="saving">保存</el-button>
      </el-form>
    </el-dialog>
  </section>
</template>
<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import Pagination from '@/components/Pagination/index.vue'
import { useTable } from '@/composables/useTable'
import { request } from '@/utils/request'
const route = useRoute()
const keyword = ref(''), chapter = ref(''), source = ref(''), owner = ref('')
const chapterOptions = ref<any[]>([])
// 下拉始终固定在下方，禁止 popper 因空间不足翻转/平移到右上角。
const chapterPopperOptions = { modifiers: [{ name: 'flip', enabled: false }, { name: 'preventOverflow', options: { altAxis: false, padding: 8 } }] }
const sourceLabels: Record<string, string> = { system: '系统词', youdao: '有道词', custom: '个人词' }
const filteredChapters = computed(() => source.value ? chapterOptions.value.filter(o => o.source === source.value) : chapterOptions.value)
function chapterLabel(opt: any) {
  const name = opt.label && opt.label !== opt.chapter_name ? `${opt.chapter_name}（${opt.label}）` : opt.chapter_name
  return `${source.value ? '' : (sourceLabels[opt.source] || opt.source) + ' · '}${name}（${opt.word_count}）`
}
async function loadChapterOptions() {
  try { chapterOptions.value = (await request('/vocabulary/chapter-options')).rows || [] } catch { chapterOptions.value = [] }
}
function onSourceChange() {
  chapter.value = ''
  search()
}
const selected = ref<number[]>([]), deleting = ref(false)
const { rows, total, page, limit, loading, failed, load, search } = useTable('/vocabulary/list', () => ({keyword: keyword.value, chapter: chapter.value, source:source.value,...(owner.value ? {owner:owner.value} : {})}))
const visible = ref(false), saving = ref(false), editing = ref<number | null>(null), variants = ref('')
const form = ref<Record<string, any>>({})
const fields = [{key:'pos',label:'词性'},{key:'meaning',label:'释义'},{key:'example',label:'例句'},{key:'extra',label:'补充'},{key:'metadata',label:'元数据'}]
function applyQuery() {
  source.value = String(route.query.source || '')
  chapter.value = String(route.query.chapter || '')
}
onMounted(() => { applyQuery(); load(); loadChapterOptions() })
watch(() => route.query, () => { applyQuery(); search() })
function open(row?: any) {
  editing.value = row?.id ?? null
  form.value = row ? {...row} : {source:source.value || 'system',user_id:null,sort_order:0,chapter_name:chapter.value,group_name:'',pos:'',meaning:'',example:'',extra:'',metadata:''}
  variants.value = row?.word.join(', ') || ''
  visible.value = true
}
async function save() {
  if (saving.value) return
  const words = variants.value.split(',').map(w => w.trim()).filter(Boolean)
  if (!words.length || !form.value.chapter_name.trim()) { ElMessage.warning('请填写章节和单词'); return }
  saving.value = true
  try {
    await request(editing.value ? `/vocabulary/${editing.value}` : '/vocabulary', {method: editing.value ? 'PUT':'POST', body:JSON.stringify({...form.value,user_id:form.value.source === 'custom' ? form.value.user_id : null,word:words,word_variants:words})})
    visible.value = false; ElMessage.success('已保存'); await Promise.all([load(), loadChapterOptions()])
  } catch {} finally { saving.value = false }
}
async function remove(id: number) {
  try { await ElMessageBox.confirm('删除词条同时清理对应学习进度，确定删除？','确认删除',{type:'warning'}) } catch {return}
  try {await request(`/vocabulary/${id}`,{method:'DELETE'}); await Promise.all([load(), loadChapterOptions()])} catch {}
}
async function batchRemove() {
  if (deleting.value) return
  try {await ElMessageBox.confirm(`确认删除选中的${selected.value.length}个词条及其单词进度？`,'批量删除',{type:'warning'})} catch {return}
  deleting.value = true
  try {await request('/vocabulary/batch-delete',{method:'POST',body:JSON.stringify({ids:selected.value})}); selected.value=[]; await Promise.all([load(), loadChapterOptions()])} catch {} finally {deleting.value=false}
}
</script>
