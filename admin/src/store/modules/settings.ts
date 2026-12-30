import { defineStore } from 'pinia'
export default defineStore('admin-settings', {
  state: () => ({ sidebarLogo: true, isDark: false, sideTheme: 'theme-dark', fixedHeader: true }),
})
