import { afterEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import GoodSearch from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import SaleProfit from './SaleProfit.vue'

const api = vi.hoisted(() => ({ query: vi.fn(), export: vi.fn(), download: vi.fn() }))
vi.mock('@/apis/openapi-apifox/xiaoshoulirunbiao', () => ({
  salesProfitUsingGet: api.query,
  salesProfitOpenApiExportUsingGet: api.export
}))
vi.mock('@/plugins/http', async original => {
  const actual = await original<typeof import('@/plugins/http')>()
  const request = vi.fn().mockResolvedValue({ code: 10000, data: { rows: [], total: 0 } })
  return { ...actual, useHttp: () => ({ get: request, post: request, request }) }
})
vi.mock('@/utils/reportMappers', () => ({ downloadExportBlob: api.download }))

const row = {
  number: 'XS-01', customer: '客户甲', time: '2026-01-01', actual: 58.135,
  total: 52.1, discount: 1, buy: 16.75, grossProfit: 41.385, grossProfitMargin: 71.19,
  cost: 5, netProfit: 36.385, netProfitMargin: 62.59, money: 2, nucleus: 1,
  list: [
    { goodsName: '商品甲', price: 13.75, nums: 2, totalInfo: 27.5, tpt: 31.075, tax: 3.575, buy: 2.5, grossProfit: 28.575 },
    { goodsName: '商品乙', price: 8.2, nums: 3, totalInfo: 24.6, tpt: 27.06, tax: 2.46, buy: 14.25, grossProfit: 12.81 }
  ]
}
const response = { code: 10000, data: { rows: [row, { ...row, number: 'XS-02', nucleus: '2', list: [] }], total: 21 } }

async function renderReport() {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  api.query.mockResolvedValue(response)
  const wrapper = mount(SaleProfit, { attachTo: document.body, global: { plugins: [ElementPlus] } })
  await flushPromises()
  return wrapper
}

enableAutoUnmount(afterEach)
afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('销售利润表', () => {
  it('按销售单展示含税收入、过账成本、费用和核销进度，按需读取完整明细', async () => {
    const wrapper = await renderReport()
    expect(api.query).toHaveBeenCalledTimes(1)
    expect(api.query).toHaveBeenCalledWith({ params: { pageIndex: 1, pageSize: 10, data: '隐藏明细' } })
    for (const text of ['XS-01', '客户甲', '58.135', '16.75', '41.385', '71.19%', '36.385', '62.59%', '部分核销', '已核销']) {
      expect(wrapper.text()).toContain(text)
    }
    expect(wrapper.text()).not.toContain('商品甲')
    await wrapper.get('.el-switch').trigger('click')
    await flushPromises()
    expect(api.query).toHaveBeenLastCalledWith({ params: { pageIndex: 1, pageSize: 10, data: '显示明细' } })
    for (const text of ['商品甲', '商品乙', '31.075', '3.575', '28.575', '12.81']) {
      expect(wrapper.text()).toContain(text)
    }
    expect(wrapper.text()).not.toContain('3.575%')
  })

  it('使用已提交的筛选项翻页并导出所有命中单据，客户传 ID', async () => {
    const wrapper = await renderReport()
    const search = wrapper.getComponent(GoodSearch)
    expect(search.props('trackPickerIds')).toBe(true)
    search.vm.$emit('search', {
      number: '  XS ', customer: '客户甲', customerId: 12, user: '小李', people: '小王',
      startTime: '2026-01-01', endTime: '2026-01-31'
    })
    await flushPromises()
    const filters = { customer: '12', number: 'XS', user: '小李', people: '小王', beginTime: '2026-01-01', leftTime: '2026-01-31', data: '隐藏明细' }
    expect(api.query).toHaveBeenLastCalledWith({ params: { ...filters, pageIndex: 1, pageSize: 10 } })
    search.vm.$emit('update:modelValue', { number: '未提交' })
    await wrapper.get('.btn-next').trigger('click')
    await flushPromises()
    expect(api.query).toHaveBeenLastCalledWith({ params: { ...filters, pageIndex: 2, pageSize: 10 } })
    const blob = new Blob(['xlsx'])
    api.export.mockResolvedValue(blob)
    await wrapper.get('.profit-actions .el-button--primary').trigger('click')
    await flushPromises()
    expect(api.export).toHaveBeenCalledWith({ params: { ...filters, pageIndex: 1, pageSize: 21 } })
    expect(api.download).toHaveBeenCalledWith(blob, expect.stringMatching(/\.xlsx$/))
  })

  it('同名制单人按 ID 查询，手动按姓名或清空时不再提交原用户', async () => {
    const wrapper = await renderReport()
    const search = wrapper.getComponent(GoodSearch)
    expect(search.props('trackUserId')).toBe(true)
    for (const [form, wanted] of [
      [{ user: '同名员工（qa-two）', userId: 'second' }, { user: 'second' }],
      [{ user: '同名员工' }, { user: '同名员工' }],
      [{ user: null, userId: undefined }, {}]
    ] as const) {
      search.vm.$emit('search', form)
      await flushPromises()
      expect(api.query).toHaveBeenLastCalledWith({
        params: { ...wanted, pageIndex: 1, pageSize: 10, data: '隐藏明细' }
      })
    }
  })

  it('旧请求晚到时保留新结果，失败后清空旧金额并允许刷新', async () => {
    const wrapper = await renderReport()
    let resolve!: (result: unknown) => void
    api.query.mockReturnValueOnce(new Promise(done => { resolve = done }))
    const search = wrapper.getComponent(GoodSearch)
    search.vm.$emit('search', { number: 'slow' })
    search.vm.$emit('search', { number: 'XS' })
    await flushPromises()
    resolve({ code: 10000, data: { rows: [], total: 0 } })
    await flushPromises()
    expect(wrapper.text()).toContain('XS-01')
    api.query.mockRejectedValueOnce(new Error('查询失败'))
    await wrapper.get('.profit-actions .el-button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('查询失败')
    expect(wrapper.text()).not.toContain('XS-01')
    expect(wrapper.get('.profit-actions .el-button--primary').attributes('disabled')).toBeDefined()
    await wrapper.get('.profit-actions .el-button').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('XS-01')
  })
})
