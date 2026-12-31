import { createRouter, createWebHashHistory } from 'vue-router'
import Layout from '@/layout/index.vue'
import { getToken } from '@/utils/auth'
import usePermissionStore from '@/store/modules/permission'

const router = createRouter({
  history: createWebHashHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/login', component: () => import('@/views/login.vue') },
    { path: '/', component: Layout, redirect: '/ielts/users', children: [
      { path: 'ielts/vocabulary', component: () => import('@/views/ielts/vocabulary/index.vue'), meta: { title: '公共词库管理' } },
      { path: 'ielts/vocabulary-stats', component: () => import('@/views/ielts/vocabulary/Stats.vue'), meta: { title: '章节词量统计' } },
      { path: 'ielts/catalog', component: () => import('@/views/ielts/vocabulary/Catalog.vue'), meta: { title: '章节与分组' } },
      { path: 'ielts/transfer', component: () => import('@/views/ielts/vocabulary/Transfer.vue'), meta: { title: '词库导入导出' } },
      { path: 'ielts/users', component: () => import('@/views/ielts/users/index.vue'), meta: { title: '用户管理' } },
      { path: 'ielts/user-stats', component: () => import('@/views/ielts/users/stats.vue'), meta: { title: '学习情况' } },
      { path: 'ielts/invitations', component: () => import('@/views/ielts/invitations/index.vue'), meta: { title: '邀请码管理' } },
      { path: 'ielts/audit', component: () => import('@/views/ielts/audit/index.vue'), meta: { title: '操作日志' } },
    ] },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})
router.beforeEach(async to => {
  if (to.path === '/login') return true
  if (!getToken()) return '/login'
  const permissions = usePermissionStore()
  if (!permissions.loaded) {
    try { await permissions.load() }
    catch { return '/login' }
  }
  return true
})
export default router
