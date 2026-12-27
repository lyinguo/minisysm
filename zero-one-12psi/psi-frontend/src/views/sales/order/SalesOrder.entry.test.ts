import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, reactive } from 'vue'
import ElementPlus, { ElTreeSelect, ElSelectV2 } from 'element-plus'
import { useUserStore } from '@/stores/user'
import SalesOrder from './SalesOrder.vue'
import { documentNavigationKey } from '@/composables/useDocumentNavigation'

const { takeOrder, addSale, load } = vi.hoisted(() => ({
  takeOrder: vi.fn(), addSale: vi.fn(), load: vi.fn().mockResolvedValue(true)
}))

vi.mock('@/stores/common', () => ({useCommonStore: () => ({
  orgTree: [{id: 'org', name: '测试组织'}], loadOrgTree: async () => undefined
})}))
vi.mock('../salesChoices', async () => {
  const { ref } = await import('vue')
  return {useSalesChoices: () => {
    const error = ref('')
    return {
      frame: ref('org'), loading: ref(false), error, customers: ref([{id: 'buyer', name: '客户甲'}]),
      warehouseOptions: ref([{value: 'room', label: '东仓'}]),
      load: async (frame: string) => {
        const loaded = await load(frame)
        error.value = loaded ? '' : '读取失败'
        return loaded
      }
    }
  }}
})
vi.mock('../orderCopy', () => ({takeOrder}))
vi.mock('./SalesOrderDetailDialog.vue', () => ({__esModule: true, default: {
  props: ['record', 'visible'],
  emits: ['update:visible'],
  template: `<button class="review" @click="$emit('update:visible', false)">{{ record.id }}</button>`
}}))
vi.mock('@/apis/sales/order', () => ({saleOrderApi: {addSale}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue', () => ({default: {name: 'OperationPopTable', template: '<div />'}}))
vi.mock('@/components/documentform/DocumentForm.vue', () => ({default: {name: 'DocumentForm', template: '<div />'}}))

const Form = defineComponent({
  setup(_, {expose}) { expose({formdata: reactive({}), validateAndFocus: async () => ({valid: true})}) },
  template: '<div />'
})

describe('direct sales entry', () => {
  it('reviews the new shipment in the same layer and returns straight to the order', async () => {
    const router = createRouter({history: createMemoryHistory(), routes: [{path: '/sales-order', component: SalesOrder}]})
    await router.push('/sales-order')
    const navigation = Object.assign(vi.fn(), {
      inPlace: true, embedded: true, parentPath: '/sales-booking', back: vi.fn().mockResolvedValue(true)
    })
    takeOrder.mockReturnValueOnce({
      id: 'source-order', number: 'XSDD-1', frame: 'org', customer: 'buyer',
      items: [{id: 'item', goods: 'p', name: '水杯', number: 'SP-1', unit: '个', price: 20, tax: 0,
        plan: {}, warehouse: 'room', available: 2}]
    })
    addSale.mockClear().mockResolvedValueOnce({code: 10000, data: {id: 'shipment', version: 'v2', items: [{id: 'sale-line'}]}})
    const wrapper = mount({ template: '<router-view />' }, {global: {
      plugins: [createPinia(), router, ElementPlus], stubs: {DocumentForm: Form},
      provide: {[documentNavigationKey]: navigation}
    }})
    try {
      await flushPromises()
      await wrapper.get('.sale-checkout .el-button--primary').trigger('click')
      await flushPromises()
      expect(addSale).toHaveBeenCalledTimes(1)
      expect(wrapper.find('.sales-issue').exists()).toBe(false)
      // The review component loads asynchronously after the save request resolves.
      await vi.waitFor(() => expect(wrapper.get('.review').text()).toBe('shipment'))
      expect(router.currentRoute.value.fullPath).toBe('/sales-order')
      expect(navigation).not.toHaveBeenCalled()
      await wrapper.get('.review').trigger('click')
      await flushPromises()
      expect(navigation.back).toHaveBeenCalledTimes(1)
      expect(wrapper.find('.review').exists()).toBe(false)
      expect(wrapper.find('.sale-checkout').exists()).toBe(false)
    } finally { wrapper.unmount() }
  })
  it('keeps the source across a choices failure and never redirects a different tab on delayed save', async () => {
    const pinia = createPinia()
    const router = createRouter({history: createMemoryHistory(),
      routes: ['/sales-order', '/sales-order-report', '/inventory-query'].map(path => ({path, component: {template: '<div />'}}))
    })
    await router.push('/sales-order')
    takeOrder.mockReturnValueOnce({
      id: 'source-order', number: 'XSDD-2', frame: 'org', customer: 'buyer',
      items: [{id: 'item', goods: 'p', name: '水杯', number: 'SP-1', unit: '个', price: 20, tax: 0,
        plan: {}, warehouse: 'room', available: 2}]
    })
    let finish!: (value: unknown) => void
    addSale.mockClear().mockImplementationOnce(() => new Promise(resolve => { finish = resolve }))
    // A real failed lookup sets an error before reporting false.
    load.mockResolvedValueOnce(false)
    const wrapper = mount(SalesOrder, {global: {plugins: [pinia, router, ElementPlus], stubs: {DocumentForm: Form}}})
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('来源订单 XSDD-2')
      expect(wrapper.find('.order-items-empty').exists()).toBe(false)
      await wrapper.findAll('button').find(b => b.text() === '重新加载客户和仓库')!.trigger('click')
      await flushPromises()
      expect(load).toHaveBeenLastCalledWith('org')
      expect(wrapper.text()).toContain('水杯')
      await wrapper.get('.sale-checkout .el-button--primary').trigger('click')
      await flushPromises()
      expect(addSale).toHaveBeenCalledWith(expect.objectContaining({
        source: 'source-order', customer: 'buyer', frame: 'org',
        items: [expect.objectContaining({source: 'item', warehouse: 'room', nums: 2})]
      }))
      await router.push('/inventory-query')
      finish({code: 10000, data: {id:'sale-id', version:'v2', items:[{id:'saved-line'}]}})
      await flushPromises()
      expect(router.currentRoute.value.path).toBe('/inventory-query')
      expect(wrapper.get('.sale-checkout .el-button--primary').text()).toBe('去核对销售单')
      await router.push('/sales-order')
      await wrapper.get('.sale-checkout .el-button--primary').trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.query.sale).toBe('sale-id')
      expect(addSale).toHaveBeenCalledTimes(1)
    } finally { wrapper.unmount() }
  })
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
    addSale.mockClear().mockResolvedValueOnce({code: 10000, data: {id: 'draft', version: 'reviewed', items: [{id: 'sale-line'}]}})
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
    const oldView = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollIntoView')
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {value: vi.fn(), configurable: true})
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
      const save = wrapper.get('.sale-checkout .el-button--primary')
      expect(save.attributes('disabled')).toBeUndefined()
      expect(scrollTo).toHaveBeenCalled()
      const focus = vi.spyOn(wrapper.get<HTMLInputElement>('.customer-select input').element, 'focus')
      await save.trigger('click')
      await flushPromises()
      expect(focus).toHaveBeenCalled()
      expect(wrapper.find('.header-form .is-error').exists()).toBe(true)
      expect(wrapper.get('.sale-warehouse .field-error').text()).toContain('请选择发货仓库')
      wrapper.get('.dispatch').getComponent(ElSelectV2).vm.$emit('change', 'room')
      await flushPromises()
      expect(wrapper.find('.sale-warehouse .field-error').exists()).toBe(false)
      await wrapper.findAll('button').find(button => button.text() === '继续添加商品')!.trigger('click')
      wrapper.getComponent({name: 'OperationPopTable'}).vm.$emit('confirm', [{id: 'b', name: '第二件', unit: '个', batch: 1, serial: 1}])
      await flushPromises()
      expect(wrapper.findAll('.sale-warehouse .field-error')).toHaveLength(0)
      expect(wrapper.get('.sale-lines').text()).toContain('请填写实际出库批次号')
      expect(wrapper.get('.sale-lines').text()).toContain('请选择批次生产日期')
      expect(wrapper.get('.sale-lines').text()).toContain('请填写出库序列号')
    } finally {
      wrapper.unmount()
      if (oldView) Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', oldView)
      else Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView')
      if (oldScroll) Object.defineProperty(HTMLElement.prototype, 'scrollTo', oldScroll)
      else Reflect.deleteProperty(HTMLElement.prototype, 'scrollTo')
    }
  })
})
