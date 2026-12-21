import type { ApiResponse, PageResult } from '@/apis/type'

// Both lists search by partial number. A task must identify exactly one record,
// including when old records share a number. Use list balances for suppliers.
export async function taskPartner<T extends { id: string }>(
  id: string,
  getPage: (index: number) => Promise<ApiResponse<PageResult<T>>>,
  current: () => boolean
) {
  for (let index = 1; current(); index++) {
    const { data } = await getPage(index)
    if (!current()) return
    if (!data) throw new Error('任务档案加载失败，请重试')
    const row = data.rows.find(item => item.id === id)
    if (row) return { total: 1, rows: [row] }
    if (!data.rows.length || data.pageIndex !== index || data.pageSize <= 0 || index * data.pageSize >= data.total) {
      throw new Error('未找到这项任务对应的档案，请返回任务表刷新')
    }
  }
}
