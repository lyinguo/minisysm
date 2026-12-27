import { onActivated, onBeforeUnmount, onDeactivated, ref, shallowReactive, shallowRef } from 'vue'
import { ServiceBusyError } from '@/apis/serviceBusy'
import type { PageDTO } from '@/components/normaltable/type'
import type { PageDTO as StockResult } from '@/apis/warehouse/inventory/type'

type Pagination = Pick<PageDTO, 'pageIndex' | 'pageSize'>

// Keep the submitted query and page in memory, never a reusable stock snapshot.
export function useStockPage<Filters extends object, Row>(
  pageSize: number,
  fallback: string,
  read: (params: Filters & Pagination) => Promise<StockResult<Row>>
) {
  const page = shallowReactive<PageDTO<Row>>({ pageIndex: 1, pageSize, total: 0, rows: [] })
  const applied = shallowRef<Filters>()
  const loading = ref(false)
  const loadError = ref('')
  let active = true
  let revision = 0
  let pending = ''

  function clear() {
    revision++
    pending = ''
    loading.value = false
    loadError.value = ''
    page.rows = []
  }

  // The workspace wraps this page in a boundary inside KeepAlive. Activate and
  // refresh together because independently registered nested hooks can run in reverse.
  onActivated(() => {
    if (active) return
    active = true
    return refresh()
  })
  onDeactivated(() => { active = false; clear() })
  onBeforeUnmount(() => { active = false; clear() })

  async function refresh(): Promise<void> {
    if (!active || !applied.value) return
    const params = { ...applied.value, pageIndex: page.pageIndex, pageSize: page.pageSize }
    const key = JSON.stringify(params)
    if (pending === key) return
    pending = key
    const current = ++revision
    loading.value = true
    loadError.value = ''
    page.rows = []
    try {
      const result = await read(params)
      if (current !== revision) return
      const total = Number(result.total ?? 0)
      const last = Math.max(1, Math.ceil(total / page.pageSize))
      // An audit or reversal may have removed the last page of a filtered list.
      if (page.pageIndex > last) {
        page.pageIndex = last
        if (total) return refresh()
      }
      page.total = total
      page.rows = result.rows || []
    } catch (error) {
      if (current !== revision) return
      loadError.value = error instanceof ServiceBusyError ? error.message : fallback
      page.total = 0
    } finally {
      if (current === revision) {
        loading.value = false
        pending = ''
      }
    }
  }

  function search(filters: Filters) {
    applied.value = filters
    page.pageIndex = 1
    return refresh()
  }

  function changePage({ pageIndex, pageSize }: Pagination) {
    if (!active || loadError.value || (page.pageIndex === pageIndex && page.pageSize === pageSize)) return
    page.pageIndex = pageIndex
    page.pageSize = pageSize
    return refresh()
  }

  return { page, loading, loadError, applied, clear, refresh, search, changePage }
}
