import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, reactive } from 'vue'
import ElementPlus, { ElTreeSelect } from 'element-plus'
import { useUserStore } from '@/stores/user'
import SalesOrder from './SalesOrder.vue'

vi.mock('@/stores/common', () => ({useCommonStore: () => ({
  orgTree: [{id: 'org', name: '测试组织'}], loadOrgTree: async () => undefined
})}))
vi.mock('../salesChoices', async () => {
  const { ref } = await import('vue')
  return {useSalesChoices: () => ({
    frame: ref('org'), loading: ref(false), error: ref(''), customers: ref([]),
    warehouseOptions: ref([]), load: async () => true
  })}
})
vi.mock('../orderCopy', () => ({takeOrder: () => undefined}))
vi.mock('@/apis/sales/order', () => ({saleOrderApi: {}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue', () => ({default: {name: 'OperationPopTable', template: '<div />'}}))
vi.mock('@/components/documentform/DocumentForm.vue', () => ({default: {name: 'DocumentForm', template: '<div />'}}))

const Form = defineComponent({
  setup(_, {expose}) { expose({formdata: reactive({})}) },
  template: '<div />'
})

describe('direct sales entry', () => {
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
