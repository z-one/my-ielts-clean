<template>
  <div v-loading="loading" class="bar-chart">
    <div v-if="!items.length" class="bar-chart__empty">暂无数据</div>
    <div v-else class="bar-chart__rows">
      <div
        v-for="item in items"
        :key="item.label"
        class="bar-chart__row"
        :class="{ 'is-active': activeLabel === item.label, 'is-clickable': clickable }"
        :title="tooltip(item)"
        :role="clickable ? 'button' : undefined"
        :tabindex="clickable ? 0 : undefined"
        :aria-pressed="clickable ? activeLabel === item.label : undefined"
        :aria-label="tooltip(item)"
        @keydown.enter.prevent="clickable && $emit('select', item.label)"
        @keydown.space.prevent="clickable && $emit('select', item.label)"
        @click="clickable && $emit('select', item.label)"
      >
        <span class="bar-chart__label" :title="item.label">{{ item.label }}</span>
        <div class="bar-chart__track">
          <div class="bar-chart__bar" :style="{ width: percent(item.value) + '%', background: color }" />
        </div>
        <span class="bar-chart__value">{{ format(item.value) }}<small v-if="unit && item.value !== null">{{ unit }}</small></span>
      </div>
    </div>
  </div>
</template>
<script setup lang="ts">
import { computed } from 'vue'

export interface BarItem { label: string; value: number | null; extra?: string }
const props = withDefaults(defineProps<{
  items: BarItem[]
  maxValue?: number
  color?: string
  unit?: string
  loading?: boolean
  activeLabel?: string
  clickable?: boolean
}>(), { color: '#409eff', unit: '', loading: false, activeLabel: '', clickable: false })

defineEmits<{ (e: 'select', label: string): void }>()

const max = computed(() => props.maxValue ?? props.items.reduce((max, item) => Math.max(max, item.value ?? 0), 0))
function percent(value: number | null) {
  if (value === null) return 0
  if (!max.value) return 0
  return value <= 0 ? 0 : Math.min(100, value / max.value * 100)
}
function format(value: number | null) {
  if (value === null) return '—'
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}
function tooltip(item: BarItem) {
  return `${item.label}：${item.value === null ? '暂无答题记录' : format(item.value) + props.unit}${item.extra ? ' · ' + item.extra : ''}`
}
</script>
<style scoped>
.bar-chart { min-height: 60px; }
.bar-chart__empty { color: #909399; text-align: center; padding: 32px 0; font-size: 14px; }
.bar-chart__rows { display: flex; flex-direction: column; gap: 8px; }
.bar-chart__row { display: flex; align-items: center; gap: 12px; padding: 3px 6px; border-radius: 4px; }
.bar-chart__row.is-clickable { cursor: pointer; }
.bar-chart__row.is-clickable:focus-visible { outline: 2px solid #409eff; outline-offset: 2px; }
.bar-chart__row.is-clickable:hover { background: #f5f7fa; }
.bar-chart__row.is-active { background: #ecf5ff; }
.bar-chart__label { width: 220px; flex: 0 0 220px; font-size: 13px; color: #606266; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.bar-chart__track { flex: 1; min-width: 0; height: 16px; background: #f0f2f5; border-radius: 3px; overflow: hidden; }
.bar-chart__bar { height: 100%; border-radius: 3px; transition: width .25s ease; }
.bar-chart__value { width: 84px; flex: 0 0 84px; text-align: right; font-size: 13px; color: #303133; font-variant-numeric: tabular-nums; }
.bar-chart__value small { color: #909399; margin-left: 2px; font-size: 12px; }
@media (max-width: 640px) { .bar-chart__label { width: 130px; flex-basis: 130px; } .bar-chart__value { width: 64px; flex-basis: 64px; } }
</style>
