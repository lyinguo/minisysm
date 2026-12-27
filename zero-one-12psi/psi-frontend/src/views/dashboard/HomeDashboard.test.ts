import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElSelect } from 'element-plus'
import Dashboard from './HomeDashboard.vue'
import { serviceBusyError } from '@/apis/serviceBusy'
import { AxiosHeaders } from 'axios'

const api = vi.hoisted(() => ({
  getStatistics: vi.fn(), getSummary: vi.fn(), getFunctions: vi.fn(),
  getOverviewPurchase: vi.fn(), getOverviewSale: vi.fn(), getOverviewStock: vi.fn(),
  getAssets: vi.fn(), getFunds: vi.fn()
}))
const push = vi.hoisted(() => vi.fn())
vi.mock('@/apis/dashboard/dashboard', () => api)
vi.mock('vue-router', () => ({ useRouter: () => ({
  resolve: () => ({ matched: [{}] }), push
}) }))
vi.mock('@/stores/user', () => ({ useUserStore: () => ({
  menus: [{href: '/report/fund/current-account', text: '资金流水'}]
}) }))
vi.mock('./PendingWork.vue', () => ({default: { template: '<div />' }}))
vi.mock('@/components/workspace/DocumentShortcuts.vue', () => ({default: { template: '<div />' }}))
vi.mock('@/components/workspace/PageGuide.vue', () => ({default: { template: '<div />' }}))
vi.mock('./DashboardGraphic.vue', () => ({
  default: {props: ['model'], template: '<div data-chart>{{model.rows[0].value}}</div>'}
}))

const result = (data: unknown) => ({code:10000, data})
const metric = { amount: 1.15, rate: '0.12' }
const statistics = result({
  dailyGross: metric, dailySales: metric, dailyCount: { amount: 1, rate: 100 }, dailyIncome: metric
})
const trend = (value: number) => result({list: [{ date: '2026-12-03', value }]})
let intersect: (flag: boolean) => void
const render = () => mount(Dashboard, {global: {plugins:[ElementPlus]}})

describe('工作台按需读数', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    vi.stubGlobal('IntersectionObserver', class {
      constructor(fn: IntersectionObserverCallback) {
        intersect = (flag: boolean) => fn([{ isIntersecting:flag } as IntersectionObserverEntry], this as unknown as IntersectionObserver)
      }
      observe() {}
      disconnect() {}
    })
    api.getStatistics.mockResolvedValue(statistics)
    api.getSummary.mockResolvedValue(result([]))
    api.getFunctions.mockResolvedValue(result([]))
    api.getOverviewPurchase.mockResolvedValue(trend(9))
    api.getOverviewSale.mockResolvedValue(trend(23))
    api.getFunds.mockResolvedValue(result({list:[{name:'现金',value:11}]}))
    api.getAssets.mockResolvedValue(result({list:[{label:'应付余额',value:'100元',to:'/payment-order'}]}))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('先展示经营指标，未滚到下方不请求余额，视口变化只请求一次', async () => {
    api.getSummary.mockReturnValue(new Promise(() => {}))
    const wrapper = render()
    try {
      await flushPromises()
      expect(wrapper.findAll('.kpi-card')).toHaveLength(4)
      expect(wrapper.get('.top-row').attributes('aria-busy')).toBe('false')
      const income = wrapper.findAll('.kpi-card')[3]
      expect(income.text()).toContain('账户入账')
      await income.trigger('click')
      expect(push).toHaveBeenCalledWith('/report/fund/current-account')
      intersect(false)
      expect(api.getFunds).not.toHaveBeenCalled()
      expect(api.getAssets).not.toHaveBeenCalled()
      intersect(true)
      intersect(true)
      await flushPromises()
      expect(api.getFunds).toHaveBeenCalledTimes(1)
      expect(api.getAssets).toHaveBeenCalledTimes(1)
      expect(wrapper.text()).toContain('应付余额')
      expect(wrapper.text()).not.toContain('总资产')
    } finally {wrapper.unmount()}
  })
  it('拒绝错误响应和空值，单项重试不重新加载其余区域', async () => {
    api.getStatistics.mockResolvedValueOnce({...statistics,code:9995})
      .mockResolvedValueOnce(result({...statistics.data as object, dailyGross:{amount:null,rate:0}}))
    const wrapper = render()
    try {
      await flushPromises()
      for (let i=0;i<2;i++) {
        expect(wrapper.find('.kpi-card').exists()).toBe(false)
        await wrapper.get('p[role="alert"] button').trigger('click')
        await flushPromises()
      }
      expect(wrapper.findAll('.kpi-card')).toHaveLength(4)
      expect(api.getSummary).toHaveBeenCalledTimes(1)
      expect(api.getOverviewPurchase).toHaveBeenCalledTimes(1)
    } finally {wrapper.unmount()}
  })
  it('经营指标限流时只在所属区域提示等待秒数，手动恢复后清除提示', async () => {
    api.getStatistics.mockRejectedValueOnce(await serviceBusyError({
      status: 429, statusText: 'Too Many Requests', headers: { 'retry-after': '2' },
      config: { headers: new AxiosHeaders() }, data: { message: '查询过于频繁，请稍后重试' }
    }))
    const wrapper = render()
    try {
      await flushPromises()
      expect(wrapper.get('p[role="alert"]').text()).toContain('查询过于频繁，请在 2 秒后重试')
      expect(api.getStatistics).toHaveBeenCalledOnce()
      await wrapper.get('p[role="alert"] button').trigger('click')
      await flushPromises()
      expect(wrapper.find('p[role="alert"]').exists()).toBe(false)
      expect(wrapper.findAll('.kpi-card')).toHaveLength(4)
      expect(api.getOverviewPurchase).toHaveBeenCalledOnce()
    } finally {wrapper.unmount()}
  })
  it('切换趋势时忽略旧响应，不重复查询同一选项', async () => {
    let finish!: (value:unknown) => void
    api.getOverviewPurchase.mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    const wrapper = render()
    try {
      const select = wrapper.getComponent(ElSelect)
      select.vm.$emit('change',2)
      select.vm.$emit('change',2)
      await flushPromises()
      finish(trend(567))
      await flushPromises()
      expect(api.getOverviewSale).toHaveBeenCalledTimes(1)
      expect(wrapper.get('.chart [data-chart]').text()).toBe('23')
    } finally {wrapper.unmount()}
  })
})
