import { defineStore } from 'pinia'
import type { AppRouteRecord } from '@/types/router/types'
import { request } from '@/utils/request'

export default defineStore('admin-permission', {
  state: () => ({ sidebarRouters: [] as AppRouteRecord[], username: '', loaded: false }),
  actions: {
    async load() {
      const [info, routes] = await Promise.all([request('/getInfo'), request('/getRouters')])
      this.username = info.user.userName
      this.sidebarRouters = routes.data
      this.loaded = true
    },
  },
})
