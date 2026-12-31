<template>
  <section class="page-card">
    <h1>学习情况 - {{ userName }}</h1>
    <p class="page-description">关注该用户的学习进度与拼错单词，将其标记为重点后，她在学习端「重点词练习」中会优先练到这些词。</p>
    <div class="toolbar"><el-button @click="router.push('/ielts/users')">返回用户列表</el-button><el-button @click="reload">刷新</el-button></div>
    <el-alert v-if="summaryFailed" title="概览加载失败，请刷新重试" type="error" />
    <el-descriptions v-else-if="summary" :column="4" border size="small" style="margin-bottom:16px">
      <el-descriptions-item label="学习单词数">{{ summary.learned_words }}</el-descriptions-item>
      <el-descriptions-item label="累计正确">{{ summary.correct_count }}</el-descriptions-item>
      <el-descriptions-item label="累计错误">{{ summary.error_count }}</el-descriptions-item>
      <el-descriptions-item label="正确率">{{ summary.accuracy === null ? '-' : summary.accuracy + '%' }}</el-descriptions-item>
      <el-descriptions-item label="错过单词数">{{ summary.error_word_count }}</el-descriptions-item>
      <el-descriptions-item label="考试次数">{{ summary.exam_count }}（均分 {{ summary.exam_avg_accuracy }}%）</el-descriptions-item>
      <el-descriptions-item label="最近练习">{{ summary.last_active || '-' }}</el-descriptions-item>
      <el-descriptions-item label="最近登录">{{ summary.last_login || '-' }}</el-descriptions-item>
    </el-descriptions>
    <h2>章节学习汇总</h2>
    <el-alert v-if="chapterFailed" title="章节汇总加载失败，请刷新重试" type="error" :closable="false" />
    <template v-else>
      <div class="toolbar">
        <el-radio-group v-model="metric" size="small">
          <el-radio-button value="learned_words">学习词数</el-radio-button>
          <el-radio-button value="correct_count">累计正确</el-radio-button>
          <el-radio-button value="error_count">累计错误</el-radio-button>
          <el-radio-button value="accuracy">正确率</el-radio-button>
          <el-radio-button value="error_word_count">错过词数</el-radio-button>
          <el-radio-button value="focus_count">重点词数</el-radio-button>
        </el-radio-group>
        <el-tag v-if="activeChapter" closable type="info" @close="selectChapter('')">章节：{{ activeChapter }}（点击关闭恢复全部）</el-tag>
      </div>
      <BarChart :items="chartItems" :unit="metric === 'accuracy' ? '%' : ''" :color="metric === 'error_count' || metric === 'error_word_count' ? '#f56c6c' : '#409eff'"
        :max-value="metric === 'accuracy' ? 100 : undefined" :loading="chapterLoading" :active-label="activeChapter" clickable @select="selectChapter" />
    </template>
    <h2 style="margin-top:24px">{{ focusOnly ? '重点词汇' : '拼错单词榜' }}（按累计错误次数排序）</h2>
    <div class="toolbar">
      <el-radio-group v-model="focusOnly" aria-label="词汇范围" @change="search">
        <el-radio-button :value="false">全部错词</el-radio-button>
        <el-radio-button :value="true">重点词汇</el-radio-button>
      </el-radio-group>
      <span v-if="focusOnly" class="page-description">包含未拼错的重点词，可与上方章节筛选组合使用。</span>
    </div>
    <el-alert v-if="failed" title="词汇列表加载失败，请刷新重试" type="error" :closable="false" />
    <el-table :data="rows" v-loading="loading" :empty-text="focusOnly ? '暂无符合条件的重点词汇' : '暂无拼错记录'" stripe>
      <el-table-column label="单词" min-width="150"><template #default="{ row }">{{ row.word.join(' / ') }}</template></el-table-column>
      <el-table-column prop="meaning" label="释义" min-width="160" />
      <el-table-column prop="chapter_name" label="章节" min-width="150" />
      <el-table-column prop="error_count" label="错误次数" width="90" sortable />
      <el-table-column prop="correct_count" label="正确次数" width="90" />
      <el-table-column label="最后错误输入" min-width="120"><template #default="{ row }">{{ row.spell_value || '-' }}</template></el-table-column>
      <el-table-column label="关注等级" width="100"><template #default="{ row }"><el-tag :type="row.focus_level === 2 ? 'danger' : row.focus_level === 1 ? 'warning' : 'info'" size="small">{{ ['普通', '关注', '重点'][row.focus_level] }}</el-tag></template></el-table-column>
      <el-table-column label="操作" width="120" fixed="right"><template #default="{ row }">
        <el-button v-if="row.focus_level === 2" link type="info" :disabled="setting.has(row.word_id)" @click="setFocus(row, 0)">取消重点</el-button>
        <el-button v-else link type="danger" :disabled="setting.has(row.word_id)" @click="setFocus(row, 2)">设为重点</el-button>
      </template></el-table-column>
    </el-table>
    <Pagination :total="total" v-model:page="page" v-model:limit="limit" @pagination="load" />
  </section>
</template>
<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import Pagination from '@/components/Pagination/index.vue'
import BarChart, { type BarItem } from '@/components/BarChart.vue'
import { useTable } from '@/composables/useTable'
import { request } from '@/utils/request'
const route = useRoute()
const router = useRouter()
const userId = Number(route.query.userId)
const userName = computed(() => String(route.query.name || `用户${userId}`))
const summary = ref<any>(null)
const summaryFailed = ref(false)
const chapterStats = ref<any[]>([])
const chapterFailed = ref(false)
const chapterLoading = ref(false)
const metric = ref('learned_words')
const activeChapter = ref('')
const focusOnly = ref(false)
const setting = reactive(new Set<number>())
const { rows, total, page, limit, loading, failed, load, search } = useTable<any>(`/users/${userId}/error-words`, () => ({ chapter: activeChapter.value, ...(focusOnly.value ? { focus_only: 'true' } : {}) }))
async function loadSummary() {
  summaryFailed.value = false
  try { summary.value = (await request(`/users/${userId}/summary`)).data }
  catch { summaryFailed.value = true }
}
async function loadChapterStats() {
  chapterFailed.value = false
  chapterLoading.value = true
  try { chapterStats.value = (await request(`/users/${userId}/chapter-stats`)).rows || [] }
  catch { chapterFailed.value = true; chapterStats.value = [] }
  finally { chapterLoading.value = false }
}
const chartItems = computed<BarItem[]>(() => chapterStats.value.map((row: any) => {
  const value = row[metric.value]
  return {
    label: row.chapter_name,
    value: value ?? null,
    extra: `学习${row.learned_words}词 · 正确${row.correct_count} · 错误${row.error_count} · 正确率${row.accuracy === null ? '-' : row.accuracy + '%'} · 重点${row.focus_count}`,
  }
}).sort((a, b) => (b.value ?? -1) - (a.value ?? -1)))
function selectChapter(label: string) {
  activeChapter.value = activeChapter.value === label ? '' : label
  search()
}
function reload() { loadSummary(); loadChapterStats(); load() }
async function setFocus(row: any, level: number) {
  if (setting.has(row.word_id)) return
  setting.add(row.word_id)
  try {
    await request(`/users/${userId}/words/${row.word_id}/focus`, { method: 'PUT', body: JSON.stringify({ focus_level: level }) })
    row.focus_level = level
    await Promise.all([loadChapterStats(), ...(focusOnly.value ? [search()] : [])])
    ElMessage.success(level === 2 ? '已设为重点，她在「重点词练习」中会优先练到' : '已取消重点')
  }
  catch { /* Request helper displays the error. */ }
  finally { setting.delete(row.word_id) }
}
onMounted(() => { if (userId) { loadSummary(); loadChapterStats(); load() } else { summaryFailed.value = true; chapterFailed.value = true } })
</script>
