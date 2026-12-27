import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, reactive } from 'vue'
import ElementPlus from 'element-plus'
import SalesBookDetailDialog from './SalesBookDetailDialog.vue'

const { get, saveDraft, getSaleOrderInfo, verifySaleOrders } = vi.hoisted(() => ({
  get: vi.fn(), saveDraft: vi.fn(), getSaleOrderInfo: vi.fn(), verifySaleOrders: vi.fn()
}))
vi.mock('@/plugins/http', () => ({ useHttp: () => ({get}) }))
vi.mock('@/apis/sales/booking/salesBookApi', () => ({
  default: {saveDraft, getSaleOrderInfo, verifySaleOrders}
}))
vi.mock('./OrderFulfillment.vue', () => ({default: {template: '<div>配货进度</div>'}}))
vi.mock('../SalesCustomerPicker.vue', () => ({default: {template: '<div />'}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue', () => ({
  default: {name: 'OperationPopTable', props: ['sales', 'booking', 'warehouse', 'existing'], template: '<div />'}
}))
vi.mock('@/components/documentform/DocumentForm.vue', () => ({default: {name: 'DocumentForm', template: '<div />'}}))

const Form = defineComponent({
  setup(_, {expose}) { expose({formdata: reactive({})}) },
  template: '<div />'
})

async function open(examine: number) {
  get.mockResolvedValue({code: 10000, data: {
    frame: 'org', customers: [{id:'buyer', name:'客户甲'}], warehouses: [{id:'room', name:'一号仓'}]
  }})
  getSaleOrderInfo.mockResolvedValue({code: 10000, data: [[{
    id: 'v1', pid: 'order', warehouse: 'room', goods: 'cup', goodsName: '水杯', nums: 2,
    unit: '个', price: 10, tax: 10, total: 20, tat: 2, tpt: 22
  }]]})
  const wrapper = mount(SalesBookDetailDialog, {
    attachTo: document.body,
    props: {visible: true, record: {
      id: 'order', version: 'v1', number: 'SO1', frame: 'org', time: '2026-12-01T00:00:00',
      customer: 'buyer', customerName: '客户甲', examine, state: 0
    }},
    global: {plugins: [ElementPlus], stubs: {
      DocumentForm: Form,
      ElDialog: {props: ['modelValue'], template: '<section v-if="modelValue"><slot /><slot name="footer" /></section>'}
    }}
  })
  await flushPromises()
  return wrapper
}

describe('销售订单详情', () => {
  it('已审核时优先配货进度，原订单明细可展开且只读', async () => {
    const wrapper = await open(1)
    try {
      expect(wrapper.get('.document-panel.sales-book-detail').attributes('data-order-id')).toBe('order')
      expect(wrapper.find('.el-dialog.is-fullscreen').exists()).toBe(false)
      expect(wrapper.text()).toContain('配货进度')
      expect(wrapper.text()).not.toContain('添加商品')
      expect(wrapper.find('.el-switch').exists()).toBe(false)
      expect(wrapper.get('.main').isVisible()).toBe(false)
      await wrapper.get('.order-lines-toggle button').trigger('click')
      expect(wrapper.get('.main').isVisible()).toBe(true)
      expect(wrapper.get('.main').text()).toContain('水杯')
      expect(wrapper.find('[contenteditable="true"]').exists()).toBe(false)
      await wrapper.get('.order-lines-toggle button').trigger('click')
      expect(wrapper.get('.main').isVisible()).toBe(false)
      await wrapper.get('.detail-heading button').trigger('click')
      await flushPromises()
      expect(wrapper.emitted('update:visible')).toEqual([[false]])
    } finally { wrapper.unmount() }
  })

  it('编辑草稿可以加商品，沿用统一仓库，按未税和含税金额分别保存，保存后才可审核', async () => {
    saveDraft.mockResolvedValue({code: 10000, data: {id: 'order', version: 'v2'}})
    verifySaleOrders.mockResolvedValue({code: 10000})
    const wrapper = await open(0)
    const button = (label: string) => wrapper.findAll('button').find(b => b.text() === label)!
    try {
      expect(get).toHaveBeenCalledWith('/sale/order/choices', {kind: 'order', frame: 'org'})
      await button('添加商品').trigger('click')
      const picker = wrapper.getComponent({name: 'OperationPopTable'})
      expect(picker.props('warehouse')).toBe('room')
      picker.vm.$emit('confirm', [{id:'book', name:'笔记本', unit:'本', salePrice:5, quantity:3}])
      await flushPromises()
      expect(button('审核订单').attributes('disabled')).toBeDefined()
      await button('保存修改').trigger('click')
      await flushPromises()
      expect(saveDraft).toHaveBeenCalledWith(expect.objectContaining({
        id: 'order', version: 'v1', total: 35, actual: 37, items: [
          expect.objectContaining({goods:'cup', warehouse:'room', nums:2}),
          expect.objectContaining({goods:'book', warehouse:'room', nums:3, tax:0})
        ]
      }))
      await button('审核订单').trigger('click')
      await flushPromises()
      expect(verifySaleOrders).toHaveBeenCalledWith({ids:['order'], versions:{order:'v2'}, num:1})
      expect(wrapper.text()).toContain('配货进度')
      expect(wrapper.get('.main').isVisible()).toBe(false)
    } finally { wrapper.unmount() }
  })
})
