<template><el-icon class="svg-icon"><component :is="icon" /></el-icon></template>
<script setup lang="ts">
import { computed } from 'vue'
import { Setting, User, Edit, Document, Fold, Expand, Histogram } from '@element-plus/icons-vue'
const props = defineProps<{ iconClass: string }>()
const icons: Record<string, any> = { system: Setting, user: User, edit: Edit, log: Document, chart: Histogram, 'menu-fold': Fold, 'menu-unfold': Expand }
const icon = computed(() => icons[props.iconClass] || Document)
</script>
