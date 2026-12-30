<template>
  <section class="page-card">
    <h1>邀请码管理</h1><p class="page-description">每个邀请码只能注册一次；明文仅在生成后显示，请及时复制并私下发送。</p>
    <div class="toolbar">
      <el-button type="primary" @click="createVisible = true">生成邀请码</el-button>
      <el-select v-model="state" placeholder="全部状态" clearable style="width:150px" aria-label="邀请码状态" @change="search"><el-option label="可使用" value="available" /><el-option label="已使用" value="used" /><el-option label="已失效" value="expired" /></el-select>
      <el-button @click="load">刷新</el-button>
    </div>
    <el-alert v-if="failed" title="加载失败，请点击刷新重试" type="error" :closable="false" />
    <el-table :data="rows" v-loading="loading" empty-text="暂无邀请码" stripe>
      <el-table-column prop="id" label="编号" width="100" />
      <el-table-column label="状态" width="120"><template #default="{ row }"><el-tag :type="row.state === 'available' ? 'success' : 'info'">{{ labels[row.state] }}</el-tag></template></el-table-column>
      <el-table-column prop="createdAt" label="创建时间（UTC）" min-width="200" />
      <el-table-column prop="expiresAt" label="过期时间（UTC）" min-width="200" />
      <el-table-column prop="usedAt" label="使用时间（UTC）" min-width="200" />
      <el-table-column label="操作" width="100" fixed="right"><template #default="{ row }"><el-button v-if="row.state === 'available'" link type="danger" :disabled="revoking.has(row.id)" @click="revoke(row.id)">作废</el-button></template></el-table-column>
    </el-table>
    <Pagination :total="total" v-model:page="page" v-model:limit="limit" @pagination="load" />
    <el-dialog v-model="createVisible" title="生成邀请码" width="min(440px, 94vw)" :close-on-click-modal="false">
      <el-form label-width="90px" @submit.prevent="generate">
        <el-form-item label="生成数量"><el-input-number v-model="count" :min="1" :max="20" /></el-form-item>
        <el-form-item label="有效天数"><el-input-number v-model="days" :min="1" :max="365" /></el-form-item>
        <el-button type="primary" native-type="submit" :loading="generating">生成</el-button>
      </el-form>
    </el-dialog>
    <el-dialog v-model="codesVisible" title="请保存邀请码" width="min(660px, 94vw)" :close-on-click-modal="false" :close-on-press-escape="false" @closed="codes = []">
      <el-alert title="关闭后无法再次查看明文。若遗失，请作废后重新生成。" type="warning" :closable="false" />
      <el-input class="codes" type="textarea" :rows="Math.min(codes.length + 2, 12)" :model-value="codes.join('\n')" readonly aria-label="新生成的邀请码" />
      <el-button type="primary" @click="copyCodes">复制全部</el-button>
      <el-button @click="codesVisible = false">已保存，关闭</el-button>
    </el-dialog>
  </section>
</template>
<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessageBox, ElMessage } from 'element-plus'
import Pagination from '@/components/Pagination/index.vue'
import { useTable } from '@/composables/useTable'
import { request } from '@/utils/request'
const state = ref('')
const labels: Record<string, string> = { available: '可使用', used: '已使用', expired: '已失效' }
const { rows, total, page, limit, loading, failed, load, search } = useTable('/invitations/list', () => ({ state: state.value }))
const createVisible = ref(false)
const codesVisible = ref(false)
const generating = ref(false)
const count = ref(1)
const days = ref(7)
const codes = ref<string[]>([])
const revoking = reactive(new Set<number>())
onMounted(load)
async function generate() {
  if (generating.value) return
  generating.value = true
  try {
    const response = await request('/invitations', { method: 'POST', body: JSON.stringify({ count: count.value, days: days.value }) })
    codes.value = response.data.codes
    createVisible.value = false
    codesVisible.value = true
    await search()
  }
  catch { /* Request helper displays the error. */ }
  finally { generating.value = false }
}
async function copyCodes() {
  try { await navigator.clipboard.writeText(codes.value.join('\n')); ElMessage.success('已复制') }
  catch { ElMessage.warning('浏览器不允许复制，请手动选中邀请码复制') }
}
async function revoke(id: number) {
  if (revoking.has(id)) return
  try { await ElMessageBox.confirm('作废后该邀请码将无法注册，确定继续？', '作废邀请码', { type: 'warning' }) }
  catch { return }
  revoking.add(id)
  try { await request(`/invitations/${id}`, { method: 'DELETE' }); ElMessage.success('邀请码已作废'); await load() }
  catch { /* Request helper displays the error. */ }
  finally { revoking.delete(id) }
}
</script>
<style scoped>.codes { margin: 20px 0; }</style>
