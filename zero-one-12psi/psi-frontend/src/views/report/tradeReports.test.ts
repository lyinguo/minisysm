import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import PurchaseOrder from './purchase/PurchaseOrder.vue'
import SaleOrder from './sales/SaleOrder.vue'
import PurchaseList from './purchase/PurchaseList.vue'
import SaleList from './sales/SaleList.vue'
import { trackingRows } from './orderTracking'

const api = vi.hoisted(() => ({ query: vi.fn(), export: vi.fn() }))
vi.mock('@/composables/useClosePopoverOnLeave', () => ({ useClosePopoverOnLeave: vi.fn() }))
vi.mock('@/components/goodSearchConpoent/GoodSearchForm.vue', () => ({
  default: { template: '<div />', methods: { resetForm() {}, dispose() {} } }
}))
vi.mock('@/apis/openapi-apifox/caigoudingdangenzongbiao', () => ({
  purchaseOrderTrackingFormUsingGet: api.query,
  purchaseOrderTrackingFormOpenApiExportUsingGet: api.export
}))
vi.mock('@/apis/openapi-apifox/xiaoshoudingdangenzongbiao', () => ({
  salesOrderTrackingFormUsingGet: api.query,
  salesOrderTrackingFormOpenApiExportUsingGet: api.export
}))
vi.mock('@/apis/report/purchase/caigoupaixingbiao', () => ({
  purchaseRankingFormUsingGet: api.query,
  purchaseRankingFormOpenApiExportUsingGet: api.export
}))
vi.mock('@/apis/report/sales/xiaoshoupaixingbiao', () => ({
  salesRankingTableUsingGet: api.query,
  salesRankingTableOpenApiExportUsingGet: api.export
}))
vi.mock('@/utils/reportMappers', async original => ({
  ...await original<typeof import('@/utils/reportMappers')>(),
  downloadExportBlob: vi.fn()
}))
const result = (rows: unknown[]) => ({ code: 10000, data: { rows, total: rows.length } })
const goods = { goodsName: '测试商品', warehouseName: '测试仓', nums: 2.5, total: 25, itemState: 0 }
const orders = [0, 1].map(examine => ({ number: 'TEST-' + examine, examine, items: [goods] }))

beforeEach(() => {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
})
afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('购销订单跟踪', () => {
  it.each([PurchaseOrder, SaleOrder])('筛选、导出、刷新都使用所选审核范围', async component => {
    api.query.mockImplementation(({ params }) => result(orders.filter(
      x => params.examine == null || x.examine === params.examine
    )))
    const wrapper = mount(component, {
      attachTo: document.body, global: { plugins: [ElementPlus] }
    })
    try {
      await flushPromises()
      expect(api.query.mock.lastCall?.[0].params).toMatchObject({ pageIndex: 1, examine: 1 })
      expect(wrapper.get('table.el-table__body').text()).toContain('已审核')
      await wrapper.get('input[value="draft"]').setValue()
      await flushPromises()
      expect(api.query.mock.lastCall?.[0].params).toMatchObject({ pageIndex: 1, examine: 0 })
      expect(wrapper.get('table.el-table__body').text()).toContain('未审核')
      await wrapper.findAll('button').find(b => b.text().trim() === '导出')!.trigger('click')
      await flushPromises()
      expect(api.export.mock.lastCall?.[0].params).toMatchObject({ examine: 0 })
      await wrapper.get('input[value="all"]').setValue()
      await flushPromises()
      expect(api.query.mock.lastCall?.[0].params).not.toHaveProperty('examine')
      expect(wrapper.get('table.el-table__body').text()).toContain('TEST-0')
      expect(wrapper.get('table.el-table__body').text()).toContain('TEST-1')
      await wrapper.findAll('button').find(b => b.text().trim() === '刷新')!.trigger('click')
      await flushPromises()
      expect(api.query.mock.lastCall?.[0].params).toMatchObject({ pageIndex: 1, examine: 1 })
    } finally {
      wrapper.unmount()
    }
  })

  it('按商品分组不会把混合审核状态误标为已审核', () => {
    const [group] = trackingRows([{ ...goods, items: [{ examine: 1 }, { examine: 0 }] }], 'sales', 1)
    expect(group.approval).toBe('含未审核')
    expect(group.children.map(x => x.approval)).toEqual(['已审核', '未审核'])
    expect(group.children[0].quantity).toBe(2.5)
  })
})

describe('购销排行', () => {
  it.each([PurchaseList, SaleList])('显示统计口径，较早的响应不能覆盖刷新结果', async component => {
    let finish!: (r: unknown) => void
    api.query.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
      .mockResolvedValueOnce(result([{ goodsName: '新结果', productName: '新结果' }]))
    const wrapper = mount(component, { attachTo: document.body, global: { plugins: [ElementPlus] } })
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('已审核')
      expect(api.query.mock.lastCall?.[0].params).toMatchObject({ pageIndex: 1, pageSize: 10 })
      await wrapper.findAll('button').find(b => b.text().trim() === '刷新')!.trigger('click')
      await flushPromises()
      finish(result([{ goodsName: '旧结果', productName: '旧结果' }]))
      await flushPromises()
      expect(wrapper.text()).toContain('新结果')
      expect(wrapper.text()).not.toContain('旧结果')
    } finally {
      wrapper.unmount()
    }
  })
})
