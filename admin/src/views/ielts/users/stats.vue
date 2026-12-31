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
    <h2>拼错单词榜（按累计错误次数排序）</h2>
    <el-alert v-if="failed" title="拼错榜加载失败，请刷新重试" type="error" :closable="false" />
    <el-table :data="rows" v-loading="loading" empty-text="暂无拼错记录" stripe>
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
import { useTable } from '@/composables/useTable'
import { request } from '@/utils/request'
const route = useRoute()
const router = useRouter()
const userId = Number(route.query.userId)
const userName = computed(() => String(route.query.name || `用户${userId}`))
const summary = ref<any>(null)
const summaryFailed = ref(false)
const setting = reactive(new Set<number>())
const { rows, total, page, limit, loading, failed, load } = useTable<any>(`/users/${userId}/error-words`)
async function loadSummary() {
  summaryFailed.value = false
  try { summary.value = (await request(`/users/${userId}/summary`)).data }
  catch { summaryFailed.value = true }
}
function reload() { loadSummary(); load() }
async function setFocus(row: any, level: number) {
  if (setting.has(row.word_id)) return
  setting.add(row.word_id)
  try {
    await request(`/users/${userId}/words/${row.word_id}/focus`, { method: 'PUT', body: JSON.stringify({ focus_level: level }) })
    row.focus_level = level
    ElMessage.success(level === 2 ? '已设为重点，她在「重点词练习」中会优先练到' : '已取消重点')
  }
  catch { /* Request helper displays the error. */ }
  finally { setting.delete(row.word_id) }
}
onMounted(() => { if (userId) { loadSummary(); load() } else summaryFailed.value = true })
</script>
