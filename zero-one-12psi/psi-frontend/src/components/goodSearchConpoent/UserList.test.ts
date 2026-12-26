import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import UserList from './UserList.vue'
import SaleSummary from '@/views/report/sales/SaleSummary.vue'
import PurchaseSummary from '@/views/report/purchase/PurchaseSummary.vue'

const api = vi.hoisted(() => ({ directory: vi.fn(), sale: vi.fn(), purchase: vi.fn() }))
vi.mock('@/apis/basicdata/customer', () => ({ CustomerAPI: { getOwnershipOptions: api.directory } }))
vi.mock('@/apis/report/sales/xiaoshouhuizongbiao', () => ({
  salesSummaryUsingGet: api.sale, salesSummaryOpenApiExportUsingGet: vi.fn()
}))
vi.mock('@/apis/report/purchase/caigouhuizongbiao', () => ({
  purchaseOrderSummaryFormUsingGet: api.purchase, purchaseOrderSummaryFormOpenApiExportUsingGet: vi.fn()
}))
vi.mock('./Warehouse.vue', () => ({ default: { template: '<div />' } }))
vi.mock('./Supplier.vue', () => ({ default: { template: '<div />' } }))
vi.mock('./Customer.vue', () => ({ default: { template: '<div />' } }))
vi.mock('./PeopleList.vue', () => ({ default: { template: '<div />' } }))

const directory = {
  currentUserId: 'first',
  organizations: [{ id: 'org', name: '采购部' }],
  users: [
    { id: 'first', frame: 'org', name: '同名员工', login: 'qa-one' },
    { id: 'second', frame: 'org', name: '同名员工', login: 'qa-two' }
  ]
}
const settings = { attachTo: document.body, global: { plugins: [ElementPlus] } }
beforeEach(() => {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  api.directory.mockResolvedValue(directory)
  for (const fn of [api.sale, api.purchase]) fn.mockResolvedValue({ code: 10000, data: { rows: [], total: 0 } })
})
enableAutoUnmount(afterEach)
afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

describe('真实制单人目录', () => {
  it('按账号区分同名用户，翻页或输入不会选中用户', async () => {
    const wrapper = mount(UserList, { ...settings, props: { pagination: { pageIndex: 1, pageSize: 1 } } })
    await flushPromises()
    expect(wrapper.text()).toContain('qa-one')
    await wrapper.get('.btn-next').trigger('click')
    expect(wrapper.text()).toContain('qa-two')
    await wrapper.get('input').setValue('QA-TWO')
    await flushPromises()
    expect(wrapper.text()).toContain('采购部')
    expect(wrapper.emitted('search')).toBeUndefined()
    await wrapper.get('.el-table__row .el-button').trigger('click')
    expect(wrapper.emitted('search')).toHaveLength(1)
    expect(wrapper.emitted('search')![0][0]).toMatchObject({
      id: 'second', name: '同名员工', realName: '同名员工', username: 'qa-two', user: 'qa-two'
    })
    expect(api.directory).toHaveBeenCalledTimes(1)
  })
  it('目录不可用时只为支持按姓名查询的页面提供手动筛选，重试后恢复', async () => {
    api.directory.mockRejectedValueOnce(new Error('forbidden'))
    const wrapper = mount(UserList, settings)
    await flushPromises()
    expect(wrapper.find('.el-table').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('按姓名筛选')
    expect(wrapper.emitted('search')).toBeUndefined()
    await wrapper.setProps({ allowManualName: true })
    await wrapper.get('input').setValue('  已知姓名 ')
    await wrapper.get('.el-alert .el-button:last-child').trigger('click')
    expect(wrapper.emitted('search')).toEqual([[{ name: '已知姓名' }]])
    await wrapper.get('.el-alert .el-button').trigger('click')
    await flushPromises()
    await wrapper.get('input').setValue('采购部')
    await flushPromises()
    expect(wrapper.findAll('.el-table__row')).toHaveLength(2)
  })
  for (const [title, component, request, expected] of [
    ['采购汇总', PurchaseSummary, api.purchase, { user: '同名员工' }],
    ['销售汇总', SaleSummary, api.sale, { userId: 'second' }]
  ] as const) {
    it(title + '按原有接口约定传递用户条件', async () => {
      const wrapper = mount(component, settings)
      await flushPromises()
      await wrapper.get('.search-btn').trigger('click')
      const select = wrapper.getComponent({ name: 'ElSelect' })
      select.vm.$emit('update:modelValue', 'user')
      select.vm.$emit('change', 'user')
      await flushPromises()
      await wrapper.get('input[placeholder="请选择用户"]').trigger('click')
      await flushPromises()
      const picker = wrapper.getComponent(UserList)
      await picker.get('input').setValue('qa-two')
      await flushPromises()
      await picker.get('.el-table__row').trigger('click')
      await flushPromises()
      await wrapper.get('.quick-lookup .el-button--primary').trigger('click')
      await flushPromises()
      expect(request.mock.calls.at(-1)?.[0].params).toMatchObject(expected)
    })
  }
})
