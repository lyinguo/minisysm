import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ElementPlus from 'element-plus'
import { flushPromises, mount } from '@vue/test-utils'
import Report from './PurchaseSalesInvoiceReport.vue'

const report = vi.hoisted(() => vi.fn())
vi.mock('@/apis/finance/otherDocuments', () => ({ TradeInvoiceAPI: { report } }))
vi.mock('@/components/goodSearchConpoent/GoodSearchForm.vue', () => ({
  default: { name: 'GoodSearch', emits: ['search'], template: '<span/>' }
}))

const invoice = { type: 'sell', number: 'EXAMPLE', invNumber: 'FIRST', invMoney: 15,
  invoice: '已开票', file: '[]', total: 100, title: '示例抬头', businessUnit: '同名单位' }
const data = [invoice, { ...invoice, invNumber: 'SECOND', invMoney: 85, file: 'example.pdf' }]
const response = (rows = data, total = rows.length) => ({ code: 10000, data: { rows, total } })
const render = () => mount(Report, { attachTo: document.body, global: { plugins: [ElementPlus] } })
let view: ReturnType<typeof render>

beforeEach(async () => {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  report.mockReset().mockResolvedValue(response())
  view = render()
  await flushPromises()
})
afterEach(() => {
  view.unmount()
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
})

describe('购销发票报表', () => {
  it('keeps detail read only, separates attachment from status and counts one source once', async () => {
    const buttons = view.findAll('button')
    expect(buttons.some(b => b.text() === '删除')).toBe(false)
    expect(view.findAll('.amount-value').map(span => span.text())).toEqual(['¥100.00', '¥100.00'])
    await buttons.find(b => b.text() === '详情')!.trigger('click')
    await flushPromises()
    const detail = document.querySelector('.invoice-readonly')!
    expect(detail.textContent).toContain('FIRST')
    expect(detail.textContent).toContain('原单开票状态已开票')
    expect(detail.textContent).toContain('开票附件无')
    expect(detail.querySelector('input, textarea')).toBeNull()
    expect(view.get('.invoice-report-container').isVisible()).toBe(false)
    await view.get('.invoice-readonly .detail-heading button').trigger('click')
    await flushPromises()
    expect(view.find('.invoice-readonly').exists()).toBe(false)
    expect(view.get('.invoice-report-container').isVisible()).toBe(true)
    expect(report).toHaveBeenCalledTimes(1)
  })
  it('sends invoice query keys used by the service and does not treat a name as an ID', async () => {
    view.findComponent({ name: 'GoodSearch' }).vm.$emit('search', {
      orderType: '销售单', customer: '同名单位', invoiceNumber: 'FIRST',
      invoiceStartDate: '2026-01-02', invoiceEndDate: '2026-01-03'
    })
    await flushPromises()
    expect(report).toHaveBeenLastCalledWith({
      pageIndex: 1, pageSize: 9999, mold: 'sell', inr: 'FIRST',
      startDate: '2026-01-02', endDate: '2026-01-03'
    })
  })
  it('ignores outdated responses and prevents a partial or empty download', async () => {
    let send!: (result: unknown) => void
    report.mockImplementationOnce(() => new Promise(resolve => { send = resolve }))
    const search = view.findComponent({ name: 'GoodSearch' })
    search.vm.$emit('search', {})
    report.mockResolvedValueOnce(response([invoice], 2))
    search.vm.$emit('search', {})
    await flushPromises()
    send(response())
    await flushPromises()
    expect(view.text()).toContain('只显示部分记录')
    const disabled = () => view.findAll('button').find(b => b.text() === '导出查询结果')!.element.disabled
    expect(disabled()).toBe(true)
    report.mockResolvedValueOnce(response([]))
    search.vm.$emit('search', {})
    await flushPromises()
    expect(disabled()).toBe(true)
    expect(view.text()).not.toContain('只显示部分记录')
  })
})
