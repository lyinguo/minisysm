import { onMounted, ref, shallowRef } from 'vue'
import type { PageDTO } from '@/components/normaltable/type'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'

type Filters = Record<string, string>
type Query<Row> = (
  params: { pageIndex: number; pageSize: number },
  success: (data: PageDTO<Row>) => void,
  fail: (error: unknown) => void
) => Promise<void>

export function useDictionaryPage<Row>(query: Query<Row>) {
  const page = shallowRef<PageDTO<Row>>({ rows: [], total: 0, pageIndex: 1, pageSize: 30 })
  const filters = ref<Filters>({})
  const loading = ref(false)
  const error = ref('')
  const applied = shallowRef<Filters>({})
  let request = 0

  // 翻页沿用上一次提交的条件，输入中的文字在点击查询或回车后才生效。
  function load(pageIndex = page.value.pageIndex, pageSize = page.value.pageSize) {
    const current = ++request
    loading.value = true
    error.value = ''
    return query({ ...applied.value, pageIndex, pageSize }, (data: PageDTO<Row>) => {
      if (current !== request) return
      const total = Number(data.total || 0)
      const lastPage = Math.max(1, Math.ceil(total / pageSize))
      if (pageIndex > lastPage) {
        load(lastPage, pageSize)
        return
      }
      page.value = { rows: data.rows || [], total, pageIndex, pageSize }
      loading.value = false
    }, reason => {
      if (current !== request) return
      error.value = extractErrorMessage(reason)
      loading.value = false
    })
  }

  function search() {
    applied.value = Object.fromEntries(Object.entries(filters.value)
      .map(([key, value]) => [key, value?.trim()])
      .filter(([, value]) => value))
    return load(1)
  }

  function reset(values: Filters = {}) {
    filters.value = values
    return search()
  }

  function paginate(next: PageDTO<Row>) {
    return load(next.pageIndex, next.pageSize)
  }

  onMounted(() => load())
  return { filters, page, loading, error, search, reset, load, paginate, applied }
}
