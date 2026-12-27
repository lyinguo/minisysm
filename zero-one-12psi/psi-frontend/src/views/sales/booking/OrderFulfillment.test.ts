import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import OrderFulfillment from './OrderFulfillment.vue'
import { documentNavigationKey } from '@/composables/useDocumentNavigation'
import type { StockPlan } from './stockPlan'

const { get, push, copy } = vi.hoisted(() => ({ get: vi.fn(), push: vi.fn(), copy: vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({ push, currentRoute: {value:{path:'/sales-booking'}} }) }))
vi.mock('@/plugins/http', () => ({ useHttp: () => ({ get }) }))
vi.mock('../orderCopy', () => ({ copyApprovedOrder: copy }))

const pick = { warehouse: 'w', name: '一号仓', nums: 1 }
const ready = { available: 1, picks: [pick], moves: [], shortage: 1 }
const draft = { id: 'd', number: 'D1', checked: 0, posted: 0 }
const checked = { id: 'c', number: 'C1', checked: 1, posted: 0 }
const posted = { id: 'p', number: 'P1', checked: 1, posted: 1 }

async function show(plan: StockPlan, docs: typeof draft[] = [], hasShipments = !!docs.length, navigate?: ReturnType<typeof vi.fn>) {
  get.mockResolvedValue({
    code: 10000,
    data: {
      state: 0, availableLines: 1, hasShipments, documents: docs,
      pending: [{ id: 'line', name: '商品', available: 2, unit: '件', plan }]
    }
  })
  const view = mount(OrderFulfillment, {
    props: { orderId: 'order', disabled: false },
    global: {
      plugins: [ElementPlus],
      provide: navigate ? { [documentNavigationKey]: Object.assign(navigate, { inPlace: true }) } : {}
    }
  })
  await flushPromises()
  return view
}

const primary = 'button.el-button--primary:not(.is-link)'

describe('sales order next step', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    copy.mockResolvedValue(true)
  })

  it.each([
    { label: '开销售单', target: 'sale', plan: ready },
    { label: '开调拨单', target: 'transfer', plan: { ...ready, picks: [], moves: [pick] } },
    { label: '缺货转采购订单', target: 'purchase', plan: { ...ready, picks: [] } }
  ])('prioritizes $label using the available stock', async ({ label, target, plan }) => {
    const view = await show(plan)
    try {
      expect(view.findAll(primary).map(button => button.text())).toEqual([label])
      expect(view.text()).toContain('缺货转采购订单')
      await view.get(primary).trigger('click')
      expect(copy).toHaveBeenCalledWith(expect.anything(), 'order', target, expect.any(Function))
    } finally { view.unmount() }
  })

  it.each([
    { docs: [posted, checked, draft], label: '去核对销售单', chosen: draft },
    { docs: [posted, checked], label: '去审核出库', chosen: checked }
  ])('opens the correct outstanding document for $label', async ({ docs, label, chosen }) => {
    const view = await show(ready, docs)
    try {
      expect(view.findAll(primary).map(button => button.text())).toEqual([label])
      expect(view.text()).toContain('继续开销售单')
      await view.get(primary).trigger('click')
      expect(push).toHaveBeenCalledWith({
        path: '/sales-order-report', query: { number: chosen.number, sale: chosen.id }
      })
      expect(copy).not.toHaveBeenCalled()
    } finally { view.unmount() }
  })

  it('keeps the order visible in its own workspace and refreshes progress when a shipment closes', async () => {
    const navigate = vi.fn().mockResolvedValue(undefined)
    const view = await show(ready, [draft], true, navigate)
    try {
      await view.get(primary).trigger('click')
      await flushPromises()
      expect(navigate).toHaveBeenCalledWith({
        path: '/sales-order-report', query: { number: draft.number, sale: draft.id }
      }, expect.any(Function))
      expect(push).not.toHaveBeenCalled()
      expect(view.emitted('leave')).toBeUndefined()
      get.mockResolvedValueOnce({ code: 10000, data: {
        state: 2, availableLines: 0, pending: [], documents: [posted], hasShipments: true
      } })
      await navigate.mock.calls[0]![1]()
      await flushPromises()
      expect(view.emitted('resume')).toHaveLength(1)
      expect(view.text()).toContain('已全部出库')
      expect(view.text()).toContain('查看出库单')
      expect(view.text()).not.toContain('去核对销售单')
    } finally { view.unmount() }
  })

  it.each([
    { label: '开销售单', path: '/sales-order' },
    { label: '开调拨单', path: '/transfer-order' },
    { label: '缺货转采购订单', path: '/purchase-booking' }
  ])('opens $label in place and ignores stale returns', async ({ label, path }) => {
    const navigate = vi.fn().mockResolvedValue(undefined)
    const view = await show({ ...ready, moves: [pick] }, [], false, navigate)
    try {
      await view.findAll('button').find(b => b.text() === label)!.trigger('click')
      await flushPromises()
      expect(view.emitted('leave')).toBeUndefined()
      await copy.mock.calls[0]![4](path)
      expect(navigate).toHaveBeenCalledWith(path, expect.any(Function))
      await view.setProps({ orderId: 'new-order' })
      await flushPromises()
      get.mockClear()
      await navigate.mock.calls[0]![1]()
      expect(get).not.toHaveBeenCalled()
      expect(view.emitted('resume')).toBeUndefined()
    } finally { view.unmount() }
  })

  it('drops a pending copy when the source dialog switches orders and does not reload the old one', async () => {
    let finish!: (success: boolean) => void
    copy.mockReturnValueOnce(new Promise<boolean>(resolve => { finish = resolve }))
    const view = await show(ready)
    try {
      await view.get(primary).trigger('click')
      const valid = copy.mock.calls[0][3]
      expect(valid()).toBe(true)
      await view.setProps({ orderId: 'replacement' })
      await flushPromises()
      expect(valid()).toBe(false)
      finish(true)
      await flushPromises()
      expect(view.emitted('leave')).toBeUndefined()
      expect(get).toHaveBeenCalledTimes(2)
      expect(view.get(primary).attributes('disabled')).toBeUndefined()
    } finally { view.unmount() }
  })

  it('does not recommend a new document when existing shipment details are inaccessible', async () => {
    const view = await show(ready, [], true)
    try {
      expect(view.text()).toContain('销售单查看权限')
      expect(view.find(primary).exists()).toBe(false)
      expect(view.text()).not.toContain('反审核后修改')
    } finally { view.unmount() }
  })
})
