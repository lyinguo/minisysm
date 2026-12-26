import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ProductAPI, productKind } from './product'

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => http }))

describe('商品实物与服务类型', () => {
  beforeEach(() => vi.clearAllMocks())

  it.each([0, 1])('查询、编辑、新增始终使用数字类型 %i', async (type) => {
    const row = { id: '1', name: '项目', unit: type ? '次' : '件', category: 'cat', number: 'n', type, stock: 0, code: 'barcode', serial: 0 }
    http.get.mockResolvedValue({ code: 10000, data: { rows: [row], total: 1 } })
    const query = await ProductAPI.getProductList({ pageIndex: 1, pageSize: 10, type: String(type) })
    expect(http.get).toHaveBeenCalledWith('/goods/query-list', expect.objectContaining({ type }))
    const item = query.data!.rows[0]
    expect(item.typeLabel).toBe(type === 1 ? '服务项目' : '实物商品')
    http.put.mockResolvedValue({ code: 10000, data: '1' })
    await ProductAPI.updateProduct({ ...item, code: item.barcode })
    expect(http.put).toHaveBeenCalledWith('/goods/update', expect.objectContaining({
      type, stock: 0, serial: 0, code: 'barcode'
    }))
    http.post.mockResolvedValue({ code: 10000, data: '2' })
    await ProductAPI.addProduct({ name: '项目', unit: type ? '次' : '件', category: 'cat', type })
    expect(http.post).toHaveBeenCalledWith('/goods/add', expect.objectContaining({ type }))
  })

  it('无效类别不能静默转成实物', () => {
    for (const kind of [2, '特殊商品', NaN]) expect(() => productKind(kind)).toThrow()
  })
})
