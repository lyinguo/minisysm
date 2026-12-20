import {it,expect,vi, afterEach} from 'vitest'
import {mount,flushPromises, enableAutoUnmount} from '@vue/test-utils'
import ElementPlus from 'element-plus'
vi.mock('./Supplier.vue',()=>({default:{template:'<div />'}}))
vi.mock('./Customer.vue',()=>({default:{template:'<div />'}}))
vi.mock('./Warehouse.vue',()=>({default:{template:'<div />'}}))
vi.mock('./Account.vue',()=>({default:{template:'<div />'}}))
vi.mock('./PeopleList.vue',()=>({default:{template:'<div />'}}))
vi.mock('./UserList.vue',()=>({default:{template:'<div />'}}))
import GoodSearch from './GoodSearchForm.vue'

enableAutoUnmount(afterEach)

const config = {
  inline: false, showNumber: true, showSupplier: false, showCustomer: false,
  showWarehouse: false, showAccount: false, showPeople: false, showUser: false,
  showBillDate: false, showArrivalDate: false, showGoods: false, showExamine: false, showState: false
}
function render(overrides = {}) {
  return mount(GoodSearch, {
    props: { config: { ...config, ...overrides } },
    global: { plugins: [ElementPlus] },
    attachTo: document.body
  })
}

it('keeps the common field visible and shares its value with more filters', async () => {
  const wrapper = render()
  const button = wrapper.get('button[aria-expanded]')
  expect(button.text()).toBe('更多筛选')
  await wrapper.get('input[placeholder="请输入单据编号"]').setValue('CG-01')
  await button.trigger('click')
  await flushPromises()
  expect(button.attributes('aria-expanded')).toBe('true')
  const panel = document.querySelector('.search-popover-body')!
  expect(panel.querySelector('input')?.value).toBe('CG-01')
  panel.querySelector<HTMLButtonElement>('.closeBtn')!.click()
  await flushPromises()
  expect(button.attributes('aria-expanded')).toBe('false')
  await button.trigger('click')
  await flushPromises()
  expect(button.attributes('aria-expanded')).toBe('true')
})

it('submits once on Enter, ignores composition and resets the submitted search', async () => {
  const wrapper = render()
  const input = wrapper.get('input')
  await input.setValue('CG-02')
  await input.trigger('keydown.enter', { isComposing: true })
  expect(wrapper.emitted('search')).toBeUndefined()
  await input.trigger('keydown.enter')
  expect(wrapper.emitted('search')).toHaveLength(1)
  await wrapper.findAll('button').find(b => b.text() === '重置')!.trigger('click')
  expect(wrapper.emitted('search')).toMatchObject([[{ number: 'CG-02' }], [{ number: '' }]])
  expect(input.element.value).toBe('')
})

it('uses configured text fields and exposes both dates for a date-only report', async () => {
  const batch = render({ showNumber: false, customFields: [{ type: 'input', key: 'batchNumber', label: '批次号' }] })
  await batch.get('input[placeholder="批次号"]').setValue('B100')
  await batch.get('button').trigger('click')
  expect(batch.emitted('search')).toMatchObject([[{ batchNumber: 'B100' }]])
  const dates = render({ showNumber: false, showRemark: false, showBillDate: true })
  expect(dates.findAll('input')).toHaveLength(2)
  expect(dates.text()).not.toContain('更多筛选')
})

it('clears one picker, keeps other conditions and resets the inline form', async () => {
  const wrapper = render({
    inline: true, showWarehouse: true, showSupplier: true, showCustomer: true,
    showPeople: true, showUser: true, showAccount: true
  })
  const current = {
    warehouse: 'A', supplier: 'B', customer: 'C', account: 'D', people: 'E', user: 'F', number: 'CG-01'
  }
  await wrapper.setProps({ modelValue: current })
  expect(wrapper.findAll('.clear-picker')).toHaveLength(6)
  await wrapper.get('button[aria-label="清除仓库"]').trigger('click')
  expect(wrapper.find('button[aria-label="清除仓库"]').exists()).toBe(false)
  expect(wrapper.findComponent({ name: 'ElDialog' }).exists()).toBe(false)
  expect(wrapper.emitted('search')).toMatchObject([[{ ...current, warehouse: '' }]])
  await wrapper.get('input[placeholder="请选择供应商"]').trigger('keydown.delete')
  expect(wrapper.emitted('search')?.[1]).toMatchObject([{ ...current, warehouse: '', supplier: '' }])
  await wrapper.findAll('button').find(b => b.text() === '重置')!.trigger('click')
  expect(wrapper.findAll('.clear-picker')).toHaveLength(0)
  expect(wrapper.emitted('search')?.[2]).toMatchObject([{ number: '', warehouse: null }])
})

it('allows clearing inside more filters without closing or prematurely submitting', async () => {
  const wrapper = render({ showWarehouse: true })
  await wrapper.setProps({ modelValue: { warehouse: 'A', number: 'CG-02' } })
  const toggle = wrapper.get('button[aria-expanded]')
  await toggle.trigger('click')
  await flushPromises()
  const panel = document.querySelector('.search-popover-body')!
  panel.querySelector<HTMLButtonElement>('button[aria-label="清除仓库"]')!.click()
  await flushPromises()
  expect(toggle.attributes('aria-expanded')).toBe('true')
  expect(wrapper.emitted('search')).toBeUndefined()
  panel.querySelector<HTMLButtonElement>('.filter-actions button')!.click()
  await flushPromises()
  expect(wrapper.emitted('search')).toMatchObject([[{ number: 'CG-02', warehouse: '' }]])
})
