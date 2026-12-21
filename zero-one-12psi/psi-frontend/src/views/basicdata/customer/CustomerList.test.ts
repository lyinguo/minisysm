import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import ElementPlus, { ElMessage } from 'element-plus'

const http = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn(), post: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => http }))
import CustomerList from './CustomerList.vue'
import CustomerExportPanel from './CustomerExportPanel.vue'
import { buildDirectory } from './ownership'

const options = {
  currentUserId: 'u1',
  organizations: [{ id: 'a', pid: '0', name: '总公司' }, { id: 'b', pid: 'a', name: '销售部' }],
  users: [{ id: 'u1', frame: 'b', name: '同名', login: 'sales1' }, { id: 'u2', frame: 'a', name: '同名', login: 'other' }]
}

describe('customer details', () => {
  it('leaves numbering to the server even if an old edit value is still present', async () => {
    http.get.mockImplementation((url: string) => Promise.resolve({
      code: 10000, data: url.endsWith('ownership-options') ? options : { rows: [], total: 0 }
    }))
    http.post.mockResolvedValueOnce({ code: 10000, message: '新增成功，客户编号为 KH20261220-000001', data: 'created' })
    const wrapper = mount(CustomerList, { global: { plugins: [createPinia(), ElementPlus] } })
    try {
      await flushPromises()
      const state = (wrapper.vm as any).$.setupState
      state.handleAdd()
      Object.assign(state.customerForm, { name: '新客户', code: 'STALE', organization: 'b', ownerUser: 'u1' })
      await state.handleSave()
      expect(http.post).toHaveBeenCalledWith(expect.stringContaining('/add-customer'),
        expect.objectContaining({ name: '新客户', frame: 'b', user: 'u1' }))
      expect(http.post.mock.calls[0][1]).not.toHaveProperty('number')
    } finally {
      wrapper.unmount()
    }
  })
  it('opens a successful detail response and preserves fields and contacts', async () => {
    http.get.mockImplementation((url: string) => Promise.resolve({
      code: 10000, message: '操作成功',
      data: url.endsWith('ownership-options') ? options : url.endsWith('query-all') ? { rows: [], total: 0 } : {
        frame: 'b', user: 'u1', py: 'oldPY',
        id: 'customer-test', name: '回归测试客户', number: 'C001',
        grade: '会员', bank: '测试银行', account: '123', tax: 'tax-test',
        data: '测试备注', contacts: JSON.stringify([{ name: '测试联系人', phone: '123', isMain: true }])
      }
    }))
    const error = vi.spyOn(ElMessage, 'error')
    const wrapper = mount(CustomerList, { global: { plugins: [createPinia(), ElementPlus] } })
    try {
      await flushPromises()
      const state = (wrapper.vm as any).$.setupState
      await state.handleView({ id: 'customer-test' })
      await flushPromises()
      expect(state.dialogVisible).toBe(true)
      expect(state.customerForm).toMatchObject({
        name: '回归测试客户', code: 'C001', level: '会员',
        bank: '测试银行', bankAccount: '123', taxNumber: 'tax-test', remark: '测试备注'
      })
      expect(state.contactList).toEqual([expect.objectContaining({ name: '测试联系人', phone: '123' })])
      expect(error).not.toHaveBeenCalled()
      http.put.mockResolvedValueOnce({ code: 10000, data: 'customer-test' })
      await state.handleSave()
      expect(http.put).toHaveBeenCalledWith(expect.stringContaining('/update-customer'),
        expect.objectContaining({
          bank: '测试银行', account: '123', tax: 'tax-test', data: '测试备注', frame: 'b', user: 'u1', py: 'oldPY',
          contacts: expect.stringContaining('测试联系人')
        }))
      expect(state.dialogVisible).toBe(false)
      expect(http.put.mock.calls[0][1]).not.toHaveProperty('balance')
      expect(http.put.mock.calls[0][1]).not.toHaveProperty('more')
    } finally {
      wrapper.unmount()
      error.mockRestore()
    }
  })

  it('distinguishes namesakes, handles a cycle and rejects mismatched assignments', () => {
    const directory = buildDirectory(options)
    expect(directory.paths.get('b')).toBe('总公司 / 销售部')
    expect(directory.users.get('u1')?.label).toBe('同名（sales1）')
    expect(directory.matches('b', 'u2')).toBe(false)
    expect(directory.matches('b', 'sales1')).toBe(false)
    expect(directory.matches('b', 'u1')).toBe(true)
    const cycle = buildDirectory({ ...options, organizations: [{ id: 'b', pid: 'b', name: '循环部门' }] })
    expect(cycle.paths.get('b')).toBe('循环部门')
  })

  it('keeps historical evidence, blocks unconfirmed saves and uses server totals on page 2', async () => {
    http.put.mockClear()
    const legacy = { id: 'old', number: 'C1', name: '客户', frame: 'a', user: 'u1' }
    http.get.mockImplementation((url: string) => Promise.resolve({
      code: 10000, data: url.endsWith('ownership-options') ? options :
        url.endsWith('query-all') ? { rows: [legacy], total: 21 } : legacy
    }))
    const wrapper = mount(CustomerList, { global: { plugins: [createPinia(), ElementPlus] } })
    try {
      await flushPromises()
      const state = (wrapper.vm as any).$.setupState
      Object.assign(state.searchForm, { organization: 'a', ownerUser: 'u1', ownershipPending: true })
      state.handlePageChange({ ...state.tablePageData, pageIndex: 2 })
      await flushPromises()
      expect(http.get).toHaveBeenLastCalledWith(expect.stringContaining('query-all'),
        expect.objectContaining({ pageIndex: 2, frame: 'a', user: 'u1', ownershipPending: true }))
      expect(state.tablePageData).toMatchObject({ total: 21, rows: [{ id: 'old' }] })
      await state.handleView(legacy)
      expect(state.originalWarning).toContain('sales1')
      expect(state.customerForm.ownerUser).toBe('')
      await state.handleSave()
      expect(http.put).not.toHaveBeenCalled()
      state.handleAdd()
      expect(state.customerForm).toMatchObject({ organization: 'b', ownerUser: 'u1' })
      state.handleBatch()
      expect(state.batchOwner).toEqual({ organization: 'b', ownerUser: 'u1' })
      expect(state.originalWarning).toBe('')
    } finally {
      wrapper.unmount()
    }
  })
})

describe('customer export preview', () => {
  it('uses current list values and blocks stale, missing or unverified data', async () => {
    const row = {
      id: 'current', code: '001', name: '客户甲', organization: 'b', ownerUser: 'u2',
      category: '零售', level: '常规'
    }
    const directory = buildDirectory(options)
    const wrapper = mount(CustomerExportPanel, {
      props: {
        rows: [row], selected: [{ ...row, id: 'another-page' }], directory,
        loading: false, failed: false
      },
      global: { plugins: [ElementPlus] }
    })
    try {
      const disabled = () => wrapper.get('.export-button-container').attributes('disabled') !== undefined
      expect(disabled()).toBe(true)
      await wrapper.setProps({ selected: [{ ...row, name: '过期', ownerUser: 'u1' }] })
      expect(disabled()).toBe(false)
      expect(wrapper.get('tbody').text()).toContain('客户甲')
      expect(wrapper.get('tbody').text()).toContain('组织不一致')
      expect(wrapper.get('tbody').text()).not.toContain('sales1')
      await wrapper.setProps({ loading: true })
      expect(disabled()).toBe(true)
      await wrapper.setProps({ loading: false, directory: null })
      expect(disabled()).toBe(true)
      await wrapper.get('.notice button').trigger('click')
      expect(wrapper.emitted('retry')).toHaveLength(1)
      await wrapper.setProps({ directory, failed: true })
      expect(disabled()).toBe(true)
    } finally {
      wrapper.unmount()
    }
  })
})
