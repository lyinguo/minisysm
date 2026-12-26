import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import GoodSearch from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import { mapCashBankRow } from '@/utils/reportMappers'
import SaleReceipt from '../sales/SaleReceipt.vue'
import CurrentAccount from './CurrentAccount.vue'
import OtherReceiptDetail from './OtherReceiptDetail.vue'

const api = vi.hoisted(() => ({
  query: vi.fn(), export: vi.fn(), download: vi.fn()
}))
vi.mock('@/apis/report/sales/xiaoshoushoukuanbiao', () => ({
  salesReceiptUsingGet: api.query,
  salesReceiptOpenApiExportUsingGet: api.export
}))
vi.mock('@/apis/openapi-apifox/xianjinyinxingbaobiao', () => ({
  cashBankStatementUsingGet: api.query,
  cashBankStatementOpenApiExportUsingGet: api.export
}))
vi.mock('@/apis/openapi-apifox/qitashouzhimingxibiao', () => ({
  otherIncomeExpenditureQueryUsingGet: api.query,
  otherIncomeExpenditureOpenApiExportUsingGet: api.export
}))
vi.mock('@/utils/reportMappers', async (original) => ({
  ...await original<typeof import('@/utils/reportMappers')>(),
  downloadExportBlob: api.download
}))
vi.mock('@/plugins/http', async (original) => {
  const actual = await original<typeof import('@/plugins/http')>()
  const request = vi.fn().mockResolvedValue({ code: 10000, data: { rows: [], total: 0 } })
  return { ...actual, useHttp: () => ({ get: request, post: request, request }) }
})

const page = (rows: unknown[]) => ({ code: 10000, data: { rows, total: rows.length } })
const day = '2025-01-31'
const dates = { startTime: day, endTime: day }
const transfer = { number: 'ZZ001', type: '转账单', time: day + ' 23:59:59', user: '制单甲' }
const cashRows = [
  { ...transfer, name: '账户甲', expend: 25, balance: 0 },
  { ...transfer, name: '账户乙', income: 25, balance: 125 }
]

beforeEach(() => {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  api.export.mockResolvedValue(new Blob(['xlsx']))
})
afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('收款、流水及其他收支报表', () => {
  it('同一转账的两笔资金变动有独立行标识，并保留单据时间', () => {
    const [outgoing, incoming] = cashRows.map(mapCashBankRow)
    expect(outgoing.key).not.toBe(incoming.key)
    expect(outgoing.sourceData.time).toEqual(transfer.time)
    expect(outgoing.out).toBe(incoming.in)
  })

  it('切换账户后，较慢的首次查询不能覆盖新结果', async () => {
    let finishInitial!: (value: ReturnType<typeof page>) => void
    const initial = new Promise(resolve => { finishInitial = resolve })
    api.query.mockReturnValueOnce(initial).mockResolvedValue(page([cashRows[1]]))
    const wrapper = mount(CurrentAccount, { attachTo: document.body, global: { plugins: [ElementPlus] } })
    try {
      await flushPromises()
      wrapper.findComponent(GoodSearch).vm.$emit('search', { account: '账户乙' })
      await flushPromises()
      finishInitial(page(cashRows))
      await flushPromises()
      expect(wrapper.text()).toContain('账户乙')
      expect(wrapper.text()).not.toContain('账户甲')
    } finally {
      wrapper.unmount()
    }
  })

  it.each([
    {
      name: '销售收款',
      component: SaleReceipt,
      rows: [{ type: '销售退货单', invoiceCollection: -5, accountsReceivableBalance: -2,
        collectionRate: 71.43, nucleus: 1, actual: -7 }],
      labels: ['¥-5.00', '¥-2.00', '71.43%', '部分核销', '本页应收余额'],
      form: { ...dates, customer: '客户甲', customerId: 'C01', writeOffStatus: '部分核销', orderType: '销售退货单' },
      params: { begintime: day, endtime: day, customer: 'C01', nucleus: 1, type: '销售退货单' }
    },
    {
      name: '现金银行',
      component: CurrentAccount,
      rows: cashRows,
      labels: ['本笔后余额', '账户甲', '账户乙', '0.00', '125.00', '制单甲'],
      form: { ...dates, supplier: '供应商甲', supplierId: 'S01', user: '制单甲', account: '账户甲' },
      params: { ...dates, supplier: 'S01', user: '制单甲', account: '账户甲' }
    },
    {
      name: '其他收支',
      component: OtherReceiptDetail,
      rows: [
        { documentNumber: 'SR01', category: '运费', income: 5 },
        { documentNumber: 'SR01', category: '安装费', income: 15 }
      ],
      labels: ['本页收入 20.00', '运费', '安装费'],
      form: { ...dates, mold: 'ice', number: 'SR01', account: '账户甲', iet: '运费' },
      params: { ...dates, documentType: 'ice', documentNumber: 'SR01', settlementAccount: '账户甲', category: '运费' }
    }
  ])('$name 查询和导出共用选定的单据、账户、状态及日期条件', async scenario => {
    api.query.mockResolvedValue(page(scenario.rows))
    const wrapper = mount(scenario.component, { attachTo: document.body, global: { plugins: [ElementPlus] } })
    try {
      await flushPromises()
      expect(wrapper.findComponent(GoodSearch).props('defaultDays')).toBe(0)
      for (const label of scenario.labels) expect(wrapper.text()).toContain(label)
      wrapper.findComponent(GoodSearch).vm.$emit('search', scenario.form)
      await flushPromises()
      const params = api.query.mock.lastCall![0].params
      expect(params).toMatchObject({ ...scenario.params, pageIndex: 1 })
      await wrapper.findAll('button').find(button => button.text().includes('导出'))!.trigger('click')
      await flushPromises()
      expect(api.export).toHaveBeenCalledWith({ params })
      expect(api.download).toHaveBeenCalledTimes(1)
    } finally {
      wrapper.unmount()
    }
  })
})
