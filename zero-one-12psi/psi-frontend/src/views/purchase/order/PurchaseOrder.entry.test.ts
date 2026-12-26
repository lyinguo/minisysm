import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, reactive } from 'vue'
import ElementPlus from 'element-plus'
import { usePurchaseStore } from '@/stores/purchase'
import PurchaseOrder from './PurchaseOrder.vue'

const addPurchaseNote = vi.hoisted(() => vi.fn())
vi.mock('@/apis/purchase/purchaseOrder', () => ({ PurchaseNoteAPI: { addPurchaseNote } }))
vi.mock('@/apis/purchase/PurchaseBooking/order', () => ({
  PurchaseOrderAPI: { eligibleSuppliers: async () => ({code: 10000, data: [{id: 'vendor', name: '测试供应商'}]}) }
}))
vi.mock('@/apis/common/api', () => ({ CommonAPI: { getWarehouseNameList: async () => [{id: 'wh', name: '测试仓库'}] } }))
vi.mock('@/components/operationpoptable/OperationPopTable.vue', () => ({ default: {template: '<div />'} }))
vi.mock('@/components/documentform/DocumentForm.vue', () => ({ default: {name: 'DocumentForm', template: '<div />'} }))

const Form = defineComponent({
  setup(_, {expose}) { expose({formdata: reactive({})}) },
  template: '<div />'
})

describe('purchase draft handoff', () => {
  it('offers adding goods before showing the empty table and payment fields', async () => {
    const pinia = createPinia()
    const router = createRouter({history: createMemoryHistory(), routes: [{path: '/purchase-order', component: {template: '<div />'}}]})
    await router.push('/purchase-order')
    const wrapper = mount(PurchaseOrder, {global: {plugins: [pinia, router, ElementPlus], stubs: {DocumentForm: Form}}})
    try {
      await flushPromises()
      expect(wrapper.get('.order-items-empty button').text()).toBe('添加商品')
      expect(wrapper.find('.table-wrapper').exists()).toBe(false)
      expect(wrapper.find('.entry-next').exists()).toBe(false)
    } finally { wrapper.unmount() }
  })

  it('keeps adding products possible on a restored draft and follows the persisted id for review', async () => {
    const pinia = createPinia()
    const router = createRouter({history: createMemoryHistory(), routes: ['/purchase-order', '/purchase-order-report'].map(path => ({
      path, component: {template: '<div />'}
    }))})
    await router.push('/purchase-order')
    const store = usePurchaseStore(pinia)
    store.savePurchaseOrderData({
      headerForm: {supplier: '测试供应商', supplierId: 'vendor', documentDate: '2026-11-17', documentNumber: 'QA-RECEIPT'},
      tableData: [{productName: '商品', goodsId: 'goods', unit: '个', warehouseId: 'wh', price: 10, quantity: 2, taxRate: 0, total: 20}],
      isChecked: true, isAudited: true
    })
    addPurchaseNote.mockResolvedValue({code: 10000, data: 'returned-id'})
    const wrapper = mount(PurchaseOrder, {global: {plugins: [pinia, router, ElementPlus], stubs: {DocumentForm: Form}}})
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('添加商品')
      expect(wrapper.text()).not.toContain('反审核')
      const action = wrapper.get('.entry-next button')
      expect(action.text()).toBe('保存草稿并去核对')
      await action.trigger('click')
      await flushPromises()
      expect(addPurchaseNote).toHaveBeenCalledTimes(1)
      expect(router.currentRoute.value.path).toBe('/purchase-order-report')
      expect(router.currentRoute.value.query).toEqual({number: 'QA-RECEIPT', receipt: 'returned-id'})
    } finally { wrapper.unmount() }
  })
})
