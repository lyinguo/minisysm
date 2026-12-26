import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, reactive } from 'vue'
import ElementPlus, { ElTreeSelect } from 'element-plus'
import { useUserStore } from '@/stores/user'
import SalesOrder from './SalesOrder.vue'

const { takeOrder, addSale } = vi.hoisted(() => ({takeOrder: vi.fn(), addSale: vi.fn()}))

vi.mock('@/stores/common', () => ({useCommonStore: () => ({
  orgTree: [{id: 'org', name: '测试组织'}], loadOrgTree: async () => undefined
})}))
vi.mock('../salesChoices', async () => {
  const { ref } = await import('vue')
  return {useSalesChoices: () => ({
    frame: ref('org'), loading: ref(false), error: ref(''), customers: ref([{id: 'buyer', name: '客户甲'}]),
    warehouseOptions: ref([{value: 'room', label: '东仓'}]), load: async () => true
  })}
})
vi.mock('../orderCopy', () => ({takeOrder}))
vi.mock('@/apis/sales/order', () => ({saleOrderApi: {addSale}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue', () => ({default: {name: 'OperationPopTable', template: '<div />'}}))
vi.mock('@/components/documentform/DocumentForm.vue', () => ({default: {name: 'DocumentForm', template: '<div />'}}))

const Form = defineComponent({
  setup(_, {expose}) { expose({formdata: reactive({}), validateAndFocus: async () => ({valid: true})}) },
  template: '<div />'
})

describe('direct sales entry', () => {
  it('hands an approved order to real review and can retry navigation without creating another sale', async () => {
    const pinia = createPinia()
    const router = createRouter({
      history: createMemoryHistory(),
      routes: ['/sales-order', '/sales-order-report'].map(path => ({path, component: {template: '<div />'}}))
    })
    await router.push('/sales-order')
    const unblock = router.beforeEach(to => to.path !== '/sales-order-report')
    takeOrder.mockReturnValueOnce({
      id: 'source-order', number: 'XSDD-1', frame: 'org', customer: 'buyer',
      items: [{id: 'item', goods: 'p', name: '水杯', number: 'SP-1', unit: '个', price: 20, tax: 0,
        plan: {}, warehouse: 'room', available: 2}]
    })
    addSale.mockResolvedValueOnce({code: 10000, data: {id: 'draft', version: 'reviewed', items: [{id: 'sale-line'}]}})
    const wrapper = mount(SalesOrder, {global: {plugins: [pinia, router, ElementPlus], stubs: {DocumentForm: Form}}})
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('来源订单 XSDD-1')
      const submit = wrapper.get('.sale-checkout .el-button--primary')
      expect(submit.text()).toBe('保存草稿并去核对')
      await submit.trigger('click')
      await flushPromises()
      expect(addSale).toHaveBeenCalledWith(expect.objectContaining({
        source: 'source-order', customer: 'buyer', frame: 'org', examine: false, check: false,
        items: [expect.objectContaining({source: 'item', warehouse: 'room', nums: 2, goods: 'p'})]
      }))
      expect(router.currentRoute.value.path).toBe('/sales-order')
      expect(wrapper.get('.sale-checkout .el-button--primary').text()).toBe('去核对销售单')
      expect(wrapper.text()).toContain('水杯')
      unblock()
      await wrapper.get('.sale-checkout .el-button--primary').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.path).toBe('/sales-order-report')
      expect(router.currentRoute.value.query.sale).toBe('draft')
      expect(addSale).toHaveBeenCalledTimes(1)
      expect(wrapper.find('.sale-checkout').exists()).toBe(false)
    } finally {
      unblock()
      wrapper.unmount()
    }
  })
  it('shows checkout only after adding products and limits choosing another organization to admins', async () => {
    const pinia = createPinia()
    const router = createRouter({history: createMemoryHistory(), routes: [{path: '/sales-order', component: {template: '<div />'}}]})
    await router.push('/sales-order')
    const user = useUserStore(pinia)
    user.user = {id: 'staff', username: 'staff', roles: ['ROLE_STAFF']}
    const wrapper = mount(SalesOrder, {global: {plugins: [pinia, router, ElementPlus], stubs: {DocumentForm: Form}}})
    const oldScroll = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollTo')
    // jsdom does not implement scrolling. Element Plus scrolls the table to the newly added row.
    const scrollTo = vi.fn()
    Object.defineProperty(HTMLElement.prototype, 'scrollTo', {value: scrollTo, configurable: true})
    try {
      await flushPromises()
      expect(wrapper.find('.sale-checkout').exists()).toBe(false)
      expect(wrapper.getComponent(ElTreeSelect).props('disabled')).toBe(true)
      user.user = {id: 'admin', username: 'admin', roles: ['ROLE_ADMIN']}
      await flushPromises()
      expect(wrapper.getComponent(ElTreeSelect).props('disabled')).toBe(false)
      await wrapper.get('.order-items-empty button').trigger('click')
      wrapper.getComponent({name: 'OperationPopTable'}).vm.$emit('confirm', [{id: 'p', name: '测试商品', unit: '个', salePrice: 10}])
      await flushPromises()
      expect(wrapper.get('.sale-checkout').text()).toContain('商品已添加，请选择客户')
      expect(wrapper.get('.sale-checkout .el-button--primary').attributes('disabled')).toBeDefined()
      expect(scrollTo).toHaveBeenCalled()
    } finally {
      wrapper.unmount()
      if (oldScroll) Object.defineProperty(HTMLElement.prototype, 'scrollTo', oldScroll)
      else Reflect.deleteProperty(HTMLElement.prototype, 'scrollTo')
    }
  })
})
