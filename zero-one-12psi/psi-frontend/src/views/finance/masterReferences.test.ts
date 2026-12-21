import { describe, it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => http }))
import Receipt from './receipt/receipt.vue'
import Payment from './payment/payment.vue'
import Transfer from './transfer/transfer.vue'

describe('finance master references', () => {
  it('uses distinct account IDs for the transfer preview and saves a draft only on request', async () => {
    http.post.mockClear()
    http.get.mockResolvedValue({ code: 10000, data: { frame: 'org', user: 'actor', accounts: [
      { id: 'a-id', name: '同名账户', number: 'A001', balance: 100 },
      { id: 'b-id', name: '同名账户', number: 'B002', balance: 40 }
    ] } })
    const wrapper = mount(Transfer, { global: { plugins: [createPinia(), ElementPlus] } })
    try {
      await flushPromises()
      const selects = wrapper.findAllComponents({ name: 'ElSelectV2' })
      selects[0].vm.$emit('update:modelValue', 'a-id')
      selects[1].vm.$emit('update:modelValue', 'b-id')
      const field = wrapper.get('input[placeholder="填写金额"]')
      await field.setValue('17')
      expect(wrapper.text()).toContain('预计 ¥83.00')
      expect(wrapper.text()).toContain('预计 ¥57.00')
      await field.setValue('101')
      expect(wrapper.text()).toContain('余额不足')
      selects[1].vm.$emit('update:modelValue', 'a-id')
      await flushPromises()
      expect(wrapper.text()).toContain('两个不同的账户')
      expect(wrapper.findAll('strong')).toHaveLength(0)
      expect(http.post).not.toHaveBeenCalled()
      selects[1].vm.$emit('update:modelValue', 'b-id')
      await field.setValue('17')
      http.post.mockResolvedValueOnce({ code: 10000, data: 'saved-id' })
      await wrapper.get('footer button.el-button--primary').trigger('click')
      await flushPromises()
      expect(http.post).toHaveBeenCalledTimes(1)
      expect(http.post).toHaveBeenCalledWith('/allot/addAllot', expect.objectContaining({
        frame: 'org', total: 17, examine: 0, allotInfoList: [expect.objectContaining({
          account: 'a-id', tat: 'b-id', money: 17
        })]
      }))
    } finally { wrapper.unmount() }
  })

  it.each([
    ['收款', Receipt, 'Customer', 'customer', { id: 'customer-id', 客户编号: 'C001', 客户名称: '客户' }],
    ['付款', Payment, 'Supplier', 'supplier', { id: 'supplier-id', 供应商编号: 'S001', 供应商名称: '供应商' }]
  ] as const)('%s stores IDs rather than display numbers', async (_, component, selection, field, row) => {
    http.get.mockResolvedValue({ code: 10000, data: { rows: [], total: 0 } })
    const wrapper = mount(component, { global: { plugins: [createPinia(), ElementPlus] } })
    try {
      await flushPromises()
      const state = (wrapper.vm as any).$.setupState
      state['current' + selection] = [row]
      state['confirm' + selection]()
      expect(state.form[field]).toBe(row.id)
      state.currentPeople = [{ id: 'real-person', 人员编号: 'P002', 人员名称: '人员' }]
      state.confirmPeople()
      expect(state.form.people).toBe('real-person')
      const previous = state.form.people
      state.currentPeople = [{ id: 'one' }, { id: 'two' }]
      state.confirmPeople()
      expect(state.form.people).toBe(previous)
    } finally { wrapper.unmount() }
  })
})
