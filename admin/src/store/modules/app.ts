import { defineStore } from 'pinia'
export default defineStore('admin-app', {
  state: () => ({ sidebar: { opened: true, hide: false, withoutAnimation: false }, device: 'desktop' }),
  actions: {
    toggleDevice(device: string) { this.device = device },
    closeSideBar(options: { withoutAnimation: boolean }) { this.sidebar.opened = false; this.sidebar.withoutAnimation = options.withoutAnimation },
    toggleSideBar() { this.sidebar.opened = !this.sidebar.opened },
  },
})
