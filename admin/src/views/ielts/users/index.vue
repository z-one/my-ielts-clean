<template>
  <section class="page-card">
    <h1>用户管理</h1><p class="page-description">管理学习站账号，禁用后该用户将无法登录或继续访问个人数据。</p>
    <form class="toolbar" @submit.prevent="search">
      <el-input v-model="keyword" placeholder="用户名 / 邮箱" clearable style="width:240px" maxlength="100" aria-label="搜索用户名或邮箱" />
      <el-select v-model="status" placeholder="全部状态" clearable style="width:140px" aria-label="用户状态"><el-option label="正常" value="0" /><el-option label="已禁用" value="1" /></el-select>
      <el-button type="primary" native-type="submit">搜索</el-button><el-button @click="load">刷新</el-button>
    </form>
    <el-alert v-if="failed" title="加载失败，请点击刷新重试" type="error" :closable="false" class="empty-error" />
    <el-table :data="rows" v-loading="loading" empty-text="暂无用户" stripe>
      <el-table-column prop="userId" label="ID" width="80" />
      <el-table-column prop="userName" label="用户名" min-width="140" />
      <el-table-column prop="email" label="邮箱" min-width="220" />
      <el-table-column label="状态" width="110"><template #default="{ row }"><el-tag :type="row.status === '0' ? 'success' : 'danger'">{{ row.status === '0' ? '正常' : '已禁用' }}</el-tag></template></el-table-column>
      <el-table-column prop="createTime" label="注册时间" min-width="190" />
      <el-table-column prop="lastLogin" label="最近登录" min-width="190" />
      <el-table-column label="操作" width="160" fixed="right"><template #default="{ row }"><el-button link type="primary" @click="router.push({ path: '/ielts/user-stats', query: { userId: row.userId, name: row.userName } })">学习情况</el-button><el-button link :type="row.status === '0' ? 'danger' : 'primary'" :disabled="changing.has(row.userId)" @click="changeStatus(row)">{{ row.status === '0' ? '禁用' : '启用' }}</el-button></template></el-table-column>
    </el-table>
    <Pagination :total="total" v-model:page="page" v-model:limit="limit" @pagination="load" />
  </section>
</template>
<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import Pagination from '@/components/Pagination/index.vue'
import { useTable } from '@/composables/useTable'
import { request } from '@/utils/request'
interface UserRow { userId: number; userName: string; status: string }
const router = useRouter()
const keyword = ref('')
const status = ref('')
const changing = reactive(new Set<number>())
const { rows, total, page, limit, loading, failed, load, search } = useTable<UserRow>('/system/user/list', () => ({ userName: keyword.value, status: status.value }))
onMounted(load)
async function changeStatus(user: UserRow) {
  if (changing.has(user.userId)) return
  try { await ElMessageBox.confirm(`确定${user.status === '0' ? '禁用' : '启用'}用户「${user.userName}」？`, '确认操作', { type: 'warning' }) }
  catch { return }
  changing.add(user.userId)
  try {
    await request('/system/user/changeStatus', { method: 'PUT', body: JSON.stringify({ userId: user.userId, status: user.status === '0' ? '1' : '0' }) })
    ElMessage.success('用户状态已更新')
    await load()
  }
  catch { /* Request helper displays the error. */ }
  finally { changing.delete(user.userId) }
}
</script>
