import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
import type { BatchOrder } from '@/utils/purchaseEntry'
import PurchaseBatchResult from './PurchaseBatchResult.vue'

const api = vi.hoisted(() => ({ submitBatch: vi.fn(), auditPurchaseOrders: vi.fn(), getPurchaseOrderList: vi.fn() }))
const push = vi.hoisted(() => vi.fn())
vi.mock('vue-router', () => ({useRouter: () => ({push})}))
vi.mock('@/apis/purchase/PurchaseBooking/order', () => ({PurchaseOrderAPI: api}))
vi.mock('./PurchaseReceiveDialog.vue', () => ({
  default: { name: 'PurchaseReceiveDialog', props: ['orderId'], template: '<div />' }
}))

function show(count = 2, submitted = false, canAudit = true) {
  const orders: BatchOrder[] = ['a', 'b'].slice(0, count).map((id, i) => ({
    id, supplierName: '供应商' + id, number: count === 1 ? 'CG' : 'CG-00' + (i + 1),
    total: 100, submitted, canAudit, version: id.repeat(64),
    lines: [{product:'商品'+id, quantity:2, unit:'件', warehouse:'一号库', amount:100}]
  }))
  return mount(PurchaseBatchResult, { props: {batchNumber:'CG', orders}, global:{plugins:[ElementPlus]} })
}

async function click(wrapper: ReturnType<typeof show>, text: string) {
  await wrapper.findAll('button').find(b => b.text() === text)!.trigger('click')
  await flushPromises()
}

describe('saved purchase batch', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
  })

  it('submits both drafts once, approves with the new versions and opens the chosen supplier only', async () => {
    api.submitBatch.mockResolvedValue({code:10000, data:{
      a:{submitted:true, version:'1'.repeat(64)}, b:{submitted:true,version:'2'.repeat(64)}
    }})
    api.auditPurchaseOrders.mockResolvedValue({code:10000,data:['a','b']})
    const wrapper = show()
    try {
      const next = () => wrapper.get('.next-step').text()
      expect(next()).toContain('批量提交审批')
      expect(wrapper.findAll('details')).toHaveLength(2)
      expect(wrapper.find('details[open]').exists()).toBe(false)
      expect(wrapper.get('summary').text()).toContain('商品明细（1 行）')
      expect(wrapper.get('footer').text()).toContain('新建下一单')
      expect(wrapper.find('.receipt-handoff').exists()).toBe(false)
      expect(wrapper.findAll('.saved-row button.is-plain')).toHaveLength(2)
      await click(wrapper, '批量提交审批（2 张）')
      expect(api.submitBatch).toHaveBeenCalledTimes(1)
      expect(api.submitBatch).toHaveBeenCalledWith([{id:'a',version:'a'.repeat(64)}, {id:'b',version:'b'.repeat(64)}])
      expect(api.auditPurchaseOrders).not.toHaveBeenCalled()
      expect(next()).toContain('审核订单')
      await click(wrapper, '批量审核（2 张）')
      expect(api.auditPurchaseOrders).toHaveBeenCalledWith(['a','b'], 1, {a:'1'.repeat(64),b:'2'.repeat(64)})
      expect(next()).toContain('到货后')
      await click(wrapper, '收货及入库进度')
      const dialog = wrapper.getComponent({name:'PurchaseReceiveDialog'})
      expect(dialog.props('orderId')).toBe('a')
      dialog.vm.$emit('created', {id:'r',number:'CGD1'})
      await flushPromises()
      expect(push).not.toHaveBeenCalled()
      expect(next()).toContain('打开采购单')
      const [first, second] = wrapper.findAll('.saved-row')
      expect(first.get('.receipt-handoff button.el-button--primary:not(.is-link)').text()).toBe('打开采购单')
      expect(second.text()).not.toContain('CGD1')
      expect(second.get('.receipt-handoff button.el-button--primary:not(.is-link)').text()).toBe('收货及入库进度')
      await click(wrapper, '打开采购单')
      expect(push).toHaveBeenCalledWith({path:'/purchase-order-report',query:{number:'CGD1',receipt:'r'}})
    } finally { wrapper.unmount() }
  })

  it('keeps each receipt bound to its supplier and routes history by the selected receipt ID', async () => {
    api.auditPurchaseOrders.mockResolvedValue({code:10000,data:['a','b']})
    const wrapper = show(2, true)
    try {
      await click(wrapper, '批量审核（2 张）')
      const [first, second] = wrapper.findAll('.saved-row')
      await second.get('.receipt-handoff button').trigger('click')
      const dialog = second.getComponent({ name: 'PurchaseReceiveDialog' })
      expect(dialog.props('orderId')).toBe('b')
      dialog.vm.$emit('created', {id: 'second', number: 'CGD2'})
      await flushPromises()
      expect(first.text()).not.toContain('CGD2')
      expect(second.text()).toContain('CGD2')
      await second.get('.receipt-handoff button.is-link').trigger('click')
      const history = second.getComponent({ name: 'PurchaseReceiveDialog' })
      history.vm.$emit('open-draft', 'CGD1', 'earlier')
      await flushPromises()
      expect(push).toHaveBeenCalledWith({path:'/purchase-order-report',query:{number:'CGD1', receipt:'earlier'}})
      expect(wrapper.findComponent({ name: 'PurchaseReceiveDialog' }).exists()).toBe(false)
      await click(wrapper, '打开采购单')
      expect(push).toHaveBeenLastCalledWith({path:'/purchase-order-report', query:{number:'CGD2', receipt:'second'}})
      expect(api.submitBatch).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })

  it('keeps a submitted order visible without offering review to a buyer', () => {
    const wrapper = show(1, true, false)
    try {
      expect(wrapper.text()).toContain('待审核')
      expect(wrapper.get('.next-step').text()).toContain('等待审核人处理')
      expect(wrapper.text()).not.toContain('审核本单')
      expect(wrapper.text()).not.toContain('收货及入库进度')
    } finally { wrapper.unmount() }
  })

  it('does not post when review is cancelled or accept a partial reply as success', async () => {
    const wrapper = show(2, true)
    try {
      vi.mocked(ElMessageBox.confirm).mockRejectedValueOnce('cancel')
      await click(wrapper, '批量审核（2 张）')
      expect(api.auditPurchaseOrders).not.toHaveBeenCalled()
      api.auditPurchaseOrders.mockResolvedValue({code:10000,data:['a']})
      api.getPurchaseOrderList.mockResolvedValue({code:10000,data:{rows:[]}})
      await click(wrapper, '批量审核（2 张）')
      expect(wrapper.text()).toContain('请核对最新状态')
      expect(wrapper.text()).not.toContain('收货及入库进度')
      expect(wrapper.text()).not.toContain('批量审核')
    } finally { wrapper.unmount() }
  })
})
