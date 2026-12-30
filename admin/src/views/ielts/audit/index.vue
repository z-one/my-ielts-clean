<template>
  <section class="page-card">
    <h1>操作日志</h1><p class="page-description">记录管理员登录、退出、用户状态调整与邀请码操作；不记录密码及邀请码明文。</p>
    <div class="toolbar"><el-button @click="load">刷新</el-button></div>
    <el-alert v-if="failed" title="加载失败，请点击刷新重试" type="error" :closable="false" />
    <el-table :data="rows" v-loading="loading" stripe empty-text="暂无操作日志">
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="adminId" label="管理员 ID" width="110" />
      <el-table-column label="操作" min-width="160"><template #default="{ row }">{{ actions[row.action] || row.action }}</template></el-table-column>
      <el-table-column prop="target" label="对象" min-width="110" />
      <el-table-column prop="detail" label="说明" min-width="200" />
      <el-table-column prop="createdAt" label="时间（UTC）" min-width="200" />
    </el-table>
    <Pagination :total="total" v-model:page="page" v-model:limit="limit" @pagination="load" />
  </section>
</template>
<script setup lang="ts">
import { onMounted } from 'vue'
import Pagination from '@/components/Pagination/index.vue'
import { useTable } from '@/composables/useTable'
const actions: Record<string, string> = { login: '登录', logout: '退出登录', 'user.status': '调整用户状态', 'invitation.create': '生成邀请码', 'invitation.revoke': '作废邀请码' }
const { rows, total, page, limit, loading, failed, load } = useTable('/audit/list')
onMounted(load)
</script>
