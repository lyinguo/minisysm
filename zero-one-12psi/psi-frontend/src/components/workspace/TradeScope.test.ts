import { describe, it, vi, expect, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
import TradeScope from './TradeScope.vue'

const { get, push } = vi.hoisted(() => ({ get: vi.fn(), push: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => ({ get }) }))
vi.mock('vue-router', () => ({
  useRouter: () => ({ push }),
  useRoute: () => ({ path: '/purchase-booking' })
}))

const frames = [
  { id: 'one', name: '总部', customers: 0, suppliers: 1, warehouses: 2, stocked: 0 },
  { id: 'two', name: '采购部', customers: 0, suppliers: 8, warehouses: 0, stocked: 0 }
]
async function render(rows = frames) {
  get.mockResolvedValueOnce({ code: 10000, data: { current: 'one', rows } })
  const page = mount(TradeScope, {
    props: { actor: 'owner', sales: false },
    global: { plugins: [ElementPlus] }
  })
  await flushPromises()
  return page
}
describe('制单组织', () => {
  beforeEach(() => {
    sessionStorage.clear()
    vi.clearAllMocks()
  })
  it('普通账号没有跨组织入口', async () => {
    const page = await render([])
    expect(page.find('.trade-scope').exists()).toBe(false)
    page.unmount()
  })
  it('另一登录账号的上次选择不会沿用', async () => {
    sessionStorage.setItem('psi.tradeActor', 'different')
    sessionStorage.setItem('psi.tradeFrame', 'two')
    const page = await render()
    expect(page.text()).toContain('供应商 1 家')
    expect(page.text()).not.toContain('恢复默认')
    page.unmount()
  })
  it('取消切换保留当前组织，缺少仓库时可带入新建页', async () => {
    sessionStorage.setItem('psi.tradeActor', 'owner')
    sessionStorage.setItem('psi.tradeFrame', 'two')
    const page = await render()
    expect(page.text()).toContain('仓库 0 个')
    await page
      .findAll('button')
      .find((b) => b.text() === '给该组织添加仓库')!
      .trigger('click')
    expect(push).toHaveBeenCalledWith({
      path: '/warehouse-manage',
      query: { forFrame: 'two', from: '/purchase-booking' }
    })
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('cancel')
    await page
      .findAll('button')
      .find((b) => b.text() === '恢复默认')!
      .trigger('click')
    await flushPromises()
    expect(confirm).toHaveBeenCalledOnce()
    expect(sessionStorage.getItem('psi.tradeFrame')).toBe('two')
    confirm.mockRestore()
    page.unmount()
    sessionStorage.clear()
  })
})
