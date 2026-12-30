import { ref } from 'vue'
import { request, queryString } from '@/utils/request'

export function useTable<T>(path: string, filters: () => Record<string, string | number> = () => ({})) {
  const rows = ref<T[]>([])
  const total = ref(0)
  const page = ref(1)
  const limit = ref(10)
  const loading = ref(false)
  const failed = ref(false)
  let sequence = 0
  async function load() {
    const current = ++sequence
    loading.value = true
    failed.value = false
    try {
      const data = await request(`${path}?${queryString({ pageNum: page.value, pageSize: limit.value, ...filters() })}`)
      if (current !== sequence) return
      rows.value = data.rows
      total.value = data.total
      if (page.value > 1 && !data.rows.length && data.total) { page.value = Math.ceil(data.total / limit.value); await load() }
    }
    catch { if (current === sequence) { failed.value = true; rows.value = [] } }
    finally { if (current === sequence) loading.value = false }
  }
  function search() { page.value = 1; return load() }
  return { rows, total, page, limit, loading, failed, load, search }
}
