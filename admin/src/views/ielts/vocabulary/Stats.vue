<template>
  <section class="page-card">
    <div class="toolbar"><router-link to="/ielts/vocabulary"><el-button>返回词条管理</el-button></router-link></div>
    <h1>章节词量统计</h1>
    <p class="page-description">按章节展示实际词条数量（含公共词与个人词），点击柱条可跳转到词条管理并筛选该章节。</p>
    <div class="toolbar">
      <el-select v-model="source" placeholder="全部来源" clearable style="width:150px">
        <el-option label="系统词" value="system" /><el-option label="有道词" value="youdao" /><el-option label="个人词" value="custom" />
      </el-select>
      <el-select v-model="sortBy" style="width:150px">
        <el-option label="按词数从多到少" value="count" /><el-option label="按章节顺序" value="order" />
      </el-select>
      <el-button @click="load">刷新</el-button>
    </div>
    <el-alert v-if="failed" title="加载失败，请点击刷新重试" type="error" :closable="false" class="empty-error" />
    <template v-else>
      <el-descriptions :column="3" border size="small" style="margin-bottom:16px">
        <el-descriptions-item label="章节数">{{ items.length }}</el-descriptions-item>
        <el-descriptions-item label="词条总数">{{ totalWords }}</el-descriptions-item>
        <el-descriptions-item label="最多词的章节">{{ topLabel }}</el-descriptions-item>
      </el-descriptions>
      <BarChart :items="items" unit="词" :loading="loading" clickable @select="goToChapter" />
    </template>
  </section>
</template>
<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import BarChart, { type BarItem } from '@/components/BarChart.vue'
import { request } from '@/utils/request'

const router = useRouter()
const source = ref('')
const sortBy = ref('count')
const loading = ref(false)
const failed = ref(false)
const options = ref<any[]>([])
const sourceLabels: Record<string, string> = { system: '系统词', youdao: '有道词', custom: '个人词' }

async function load() {
  loading.value = true
  failed.value = false
  try { options.value = (await request('/vocabulary/chapter-options')).rows || [] }
  catch { failed.value = true; options.value = [] }
  finally { loading.value = false }
}

const filtered = computed(() => source.value ? options.value.filter(o => o.source === source.value) : options.value)
function labelOf(opt: any) {
  const name = opt.label && opt.label !== opt.chapter_name ? `${opt.chapter_name}（${opt.label}）` : opt.chapter_name
  return `${source.value ? '' : (sourceLabels[opt.source] || opt.source) + ' · '}${name}`
}
const items = computed<BarItem[]>(() => {
  const list = filtered.value.slice()
  if (sortBy.value === 'count') list.sort((a, b) => b.word_count - a.word_count || a.chapter_name.localeCompare(b.chapter_name))
  else list.sort((a, b) => {
    const s = (sourceLabels[a.source] ? ['system', 'youdao', 'custom'].indexOf(a.source) - ['system', 'youdao', 'custom'].indexOf(b.source) : 0)
    return s || (a.sort_order - b.sort_order) || a.chapter_name.localeCompare(b.chapter_name)
  })
  return list.map(o => ({ label: labelOf(o), value: o.word_count, extra: sourceLabels[o.source] || o.source }))
})
const totalWords = computed(() => items.value.reduce((sum, i) => sum + (i.value ?? 0), 0))
const topLabel = computed(() => items.value.length ? items.value.reduce((a, b) => (b.value ?? 0) > (a.value ?? 0) ? b : a).label : '-')
function goToChapter(label: string) {
  const opt = filtered.value.find(o => labelOf(o) === label)
  if (!opt) return
  const query: Record<string, string> = { chapter: opt.chapter_name }
  query.source = opt.source
  router.push({ path: '/ielts/vocabulary', query })
}
onMounted(load)
</script>
