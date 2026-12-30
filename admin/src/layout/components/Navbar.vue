<template>
  <header class="navbar">
    <Hamburger :is-active="app.sidebar.opened" aria-label="展开或收起菜单" @toggle-click="app.toggleSideBar()" />
    <span class="page-title">{{ route.meta.title || '管理后台' }}</span>
    <span class="account">{{ permission.username }}</span>
    <el-button text @click="logout">退出登录</el-button>
  </header>
</template>
<script setup lang="ts">
import { useRoute } from 'vue-router'
import Hamburger from '@/components/Hamburger/index.vue'
import useAppStore from '@/store/modules/app'
import usePermissionStore from '@/store/modules/permission'
import { request } from '@/utils/request'
import { removeToken } from '@/utils/auth'
const app = useAppStore()
const permission = usePermissionStore()
const route = useRoute()
async function logout() {
  try {
    await request('/logout', { method: 'POST' })
    removeToken()
    window.location.replace('/admin/#/login')
  }
  catch { /* Request helper displays the failure; keep session for a retry. */ }
}
</script>
