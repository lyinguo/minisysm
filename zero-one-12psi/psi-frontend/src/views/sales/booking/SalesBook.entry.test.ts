import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { defineComponent, reactive } from 'vue'
import { createRouter, createMemoryHistory } from 'vue-router'
import ElementPlus, { ElInputNumber } from 'element-plus'
import SalesBook from './SalesBook.vue'
import { checkLine } from './salesFields'

const { saveDraft } = vi.hoisted(() => ({ saveDraft: vi.fn() }))
vi.mock('@/apis/sales/booking/salesBookApi', () => ({default:{saveDraft}}))
vi.mock('@/plugins/http', () => ({useHttp: () => ({
  get: async () => ({code: 10000, data: {frame:'org', customers:[{id:'c', name:'客户'}], warehouses:[]}}),
  post: async () => ({code: 10000, data:[{ picks:[], moves:[], shortage:1, available:0 }]})
})}))
vi.mock('./OrderFulfillment.vue', () => ({default:{template:'<div />'}}))
vi.mock('../SalesCustomerPicker.vue', () => ({default:{name:'SalesCustomerPicker', template:'<div />'}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue', () => ({default:{name:'OperationPopTable', template:'<div />'}}))
vi.mock('@/components/documentform/DocumentForm.vue', () => ({default:{name:'DocumentForm', template:'<div />'}}))
const Form = defineComponent({
  setup(_, {expose}) { expose({formdata: reactive({})}) },
  template: '<div />'
})

describe('sales entry validation', () => {
  it('permits automatic allocation on orders but requires a real warehouse before shipping', () => {
    const line = {productName:'水杯', goodsId:'p', unit:'个', price:0, quantity:1, discount:0, taxRate:0, warehouse:''}
    const rooms = new Map([['wh', '中心仓']])
    expect(checkLine(line,rooms,'booking')).toEqual({})
    expect(checkLine(line,rooms,'direct').warehouse).toContain('请选择')
    expect(checkLine({...line,warehouse:'gone'},rooms,'linked').warehouse).toContain('重新配货')
    expect(checkLine({...line,warehouse:'wh',serialEnabled:true,serialText:'A\n A '},rooms,'direct').serial).toContain('重复')
    expect(checkLine({...line,warehouse:'wh',available:0.5},rooms,'linked').quantity).toContain('最多可开')
  })
  it('focuses the first error and keeps all entries while the user corrects them', async () => {
    const router = createRouter({history:createMemoryHistory(),routes:[{path:'/sales-booking', component:SalesBook}]})
    await router.push('/sales-booking')
    const wrapper = mount({template:'<router-view />'}, {global:{plugins:[router,ElementPlus],stubs:{DocumentForm:Form}}})
    try {
      await flushPromises()
      await wrapper.get('.order-items-empty button').trigger('click')
      wrapper.getComponent({name:'OperationPopTable'}).vm.$emit('confirm', [{id:'p',name:'水杯',code:'G',unit:'个',salePrice:10}])
      await flushPromises()
      const customer = wrapper.get<HTMLInputElement>('.customer-select input')
      const focus = vi.spyOn(customer.element, 'focus')
      const submit = wrapper.get('.next button')
      wrapper.get('.sale-line').findAllComponents(ElInputNumber)[1].vm.$emit('update:modelValue', 0)
      await submit.trigger('click')
      await flushPromises()
      expect(focus).toHaveBeenCalled()
      expect(wrapper.get('.header-form .field-message').text()).toContain('客户')
      expect(wrapper.get('.sale-line .field-message').text()).toContain('数量')
      expect(saveDraft).not.toHaveBeenCalled()
      await customer.trigger('click')
      await flushPromises()
      wrapper.getComponent({name:'SalesCustomerPicker'}).vm.$emit('search', {id:'c', name:'客户'})
      wrapper.get('.sale-line').findAllComponents(ElInputNumber)[1].vm.$emit('update:modelValue', 2)
      await flushPromises()
      expect(wrapper.find('.field-error').exists()).toBe(false)
      expect(wrapper.get('.next').text()).toContain('20.00')
      expect(wrapper.get('.sale-line').text()).toContain('水杯')
    } finally { wrapper.unmount() }
  })
})
