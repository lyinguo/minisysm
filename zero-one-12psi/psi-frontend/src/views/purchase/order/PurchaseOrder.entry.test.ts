import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, reactive } from 'vue'
import ElementPlus from 'element-plus'
import { usePurchaseStore } from '@/stores/purchase'
import PurchaseOrder from './PurchaseOrder.vue'

const { addPurchaseNote, suppliers, warehouses } = vi.hoisted(() => ({
  addPurchaseNote: vi.fn(),
  suppliers: vi.fn().mockResolvedValue({code: 10000, data: [{id: 'vendor', name: '测试供应商'}]}),
  warehouses: vi.fn().mockResolvedValue([{id: 'wh', name: '测试仓库'}])
}))
vi.mock('@/apis/purchase/purchaseOrder', () => ({ PurchaseNoteAPI: { addPurchaseNote } }))
vi.mock('@/apis/purchase/PurchaseBooking/order', () => ({
  PurchaseOrderAPI: { eligibleSuppliers: suppliers }
}))
vi.mock('@/apis/common/api', () => ({ CommonAPI: { getWarehouseNameList: warehouses } }))
vi.mock('@/components/operationpoptable/OperationPopTable.vue', () => ({ default: {
  name: 'OperationPopTable', emits: ['confirm'], template: '<div class="test-picker" />'
} }))
vi.mock('@/components/documentform/DocumentForm.vue', () => ({ default: {name: 'DocumentForm', template: '<div />'} }))

const Form = defineComponent({
  setup(_, {expose}) { expose({formdata: reactive({}), validateAndFocus: async () => ({valid:true})}) },
  template: '<div />'
})

describe('purchase draft handoff', () => {
  it('restores before lookups resolve, ignores an old tab response and retries navigation without another receipt', async () => {
    const pinia = createPinia()
    const router = createRouter({history: createMemoryHistory(),
      routes: ['/purchase-order', '/purchase-order-report'].map(path => ({path, component: {template: '<div />'}}))
    })
    await router.push('/purchase-order')
    const store = usePurchaseStore(pinia)
    store.savePurchaseOrderData({
      headerForm: {supplier: '供应商', supplierId: 'vendor', documentDate: '2026-11-17', documentNumber: 'QA-RESTORE'},
      tableData: [{productName: '商品', goodsId: 'goods', unit: '个', warehouseId: 'wh', price: 10, quantity: 2, taxRate: 0}],
      isChecked: false, isAudited: false
    })
    let oldWarehouses!: (value: unknown) => void
    let oldSuppliers!: (value: unknown) => void
    warehouses.mockImplementationOnce(() => new Promise(resolve => { oldWarehouses = resolve }))
    suppliers.mockImplementationOnce(() => new Promise(resolve => { oldSuppliers = resolve }))
    addPurchaseNote.mockClear().mockResolvedValue({code: 10000, data: 'receipt-id'})
    const unblock = router.beforeEach(to => to.path !== '/purchase-order-report')
    const wrapper = mount({
      data: () => ({ active: true }), components: { PurchaseOrder },
      template: '<keep-alive><PurchaseOrder v-if="active" /></keep-alive>'
    }, {global: {plugins: [pinia, router, ElementPlus], stubs: {DocumentForm: Form}}})
    try {
      await flushPromises()
      expect(wrapper.get('.entry-next button').attributes('disabled')).toBeDefined()
      await wrapper.get('input[aria-label="第 1 行数量"]').setValue('4')
      await wrapper.setData({active: false})
      await wrapper.setData({active: true})
      await flushPromises()
      oldWarehouses([{id: 'removed', name: '旧仓库'}])
      oldSuppliers({code: 10000, data:[{id: 'old', name: '旧供应商'}]})
      await flushPromises()
      expect(wrapper.get('.entry-next strong').text()).toContain('40 元')
      await wrapper.get('.entry-next button').trigger('click')
      await flushPromises()
      expect(addPurchaseNote).toHaveBeenCalledTimes(1)
      expect(router.currentRoute.value.path).toBe('/purchase-order')
      expect(wrapper.find('.entry-next').exists()).toBe(false)
      expect(store.getPurchaseOrderData).toBeNull()
      unblock()
      await wrapper.findAll('button').find(item => item.text() === '去核对采购单')!.trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.query).toEqual({number: 'QA-RESTORE', receipt: 'receipt-id'})
      expect(addPurchaseNote).toHaveBeenCalledTimes(1)
    } finally {
      unblock()
      wrapper.unmount()
      addPurchaseNote.mockReset()
    }
  })

  it('keeps manual lines after a warehouse lookup error and clears only disabled choices after retry', async () => {
    const pinia = createPinia()
    const router = createRouter({history:createMemoryHistory(), routes:[{path:'/purchase-order', component: {template:'<div />'}}]})
    await router.push('/purchase-order')
    usePurchaseStore(pinia).savePurchaseOrderData({
      headerForm: {supplier: '已停用', supplierId: 'inactive', documentDate: '2026-11-17', documentNumber: 'QA-RETRY'},
      tableData: ['wh','inactive'].map(warehouseId => ({productName:'商品', goodsId:'goods', unit:'个', warehouseId, price:10, quantity:2, taxRate:0})),
      isChecked:false, isAudited:false
    })
    warehouses.mockRejectedValueOnce(new Error('查询失败'))
    const wrapper = mount(PurchaseOrder, {global:{plugins:[pinia, router, ElementPlus]}})
    try {
      await flushPromises()
      expect(wrapper.get('.entry-next button').attributes('disabled')).toBeDefined()
      await wrapper.findAll('button').find(item => item.text() === '重新加载仓库')!.trigger('click')
      await flushPromises()
      await wrapper.get('.entry-next button').trigger('click')
      await flushPromises()
      expect(wrapper.find('#receipt-supplier').exists()).toBe(true)
      expect(wrapper.find('#receipt-warehouse-0').exists()).toBe(false)
      expect(wrapper.find('#receipt-warehouse-1').exists()).toBe(true)
      expect(wrapper.get('.entry-next strong').text()).toContain('40 元')
      expect(addPurchaseNote).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('keeps the supplier order separate, validates received quantities and adds only real lines', async () => {
    const pinia = createPinia()
    const router = createRouter({history: createMemoryHistory(), routes: [{path: '/purchase-order', component: {template: '<div />'}}]})
    await router.push('/purchase-order')
    const store = usePurchaseStore(pinia)
    store.savePurchaseBookData({
      headerForm: {supplier: '采购计划', documentNumber:'PLAN', documentDate:'2026-11-17'},
      tableData: [{productName:'订货', quantity:100}], isAudited:false
    })
    const wrapper = mount(PurchaseOrder, {global: {plugins: [pinia, router, ElementPlus], stubs: {DocumentForm: Form}}})
    async function add(name: string) {
      await wrapper.findAll('button').find(btn => btn.text() === '添加商品')!.trigger('click')
      wrapper.getComponent({name:'OperationPopTable'}).vm.$emit('confirm', [{id:name,name,unit:'件',price:10}])
      await flushPromises()
    }
    try {
      await flushPromises()
      await add('商品甲')
      expect(wrapper.findAll('.table-wrapper .receipt-line')).toHaveLength(1)
      expect(wrapper.get('.receipt-extras button').attributes('aria-expanded')).toBe('false')
      await wrapper.get('input[aria-label="第 1 行数量"]').setValue('0')
      await wrapper.get('.entry-next button').trigger('click')
      await flushPromises()
      expect(wrapper.get('#receipt-supplier').text()).toContain('供应商')
      expect(wrapper.get('#receipt-warehouse-0').text()).toContain('仓库')
      expect(wrapper.get('#receipt-quantity-0').text()).toContain('大于 0')
      expect(addPurchaseNote).not.toHaveBeenCalled()
      await wrapper.get('input[aria-label="第 1 行数量"]').setValue('60')
      expect(wrapper.find('#receipt-quantity-0').exists()).toBe(false)
      expect(wrapper.get('.entry-next strong').text()).toContain('600 元')
      wrapper.get('.goods-toolbar').getComponent({name: 'ElSelectV2'}).vm.$emit('change', 'wh')
      await add('商品乙')
      expect(store.getPurchaseOrderData?.tableData.map(row => row.warehouseId)).toEqual(['wh','wh'])
      expect(wrapper.findAll('.table-wrapper .receipt-line')).toHaveLength(2)
      for (let n=0;n<2;n++) {
        await wrapper.get('.table-wrapper .el-button--danger').trigger('click')
        await flushPromises()
      }
      expect(wrapper.find('.table-wrapper').exists()).toBe(false)
      await add('新商品')
      expect(wrapper.get('.entry-next strong').text()).toContain('1 行商品')
      expect(store.getPurchaseBookData?.tableData).toEqual([{productName:'订货',quantity:100}])
    } finally { wrapper.unmount() }
  })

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
