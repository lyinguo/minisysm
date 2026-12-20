import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import ElementPlus, { ElMessage } from 'element-plus'
import SupplierList from './SupplierList.vue'

const list = vi.hoisted(() => vi.fn())
vi.mock('@/apis/basicdata/supplier', () => ({ SupplierAPI: { getSupplierList: list } }))
vi.mock('@/apis/basicdata/customer', () => ({
  CustomerAPI: { getOwnershipOptions: async () => ({ organizations: [], users: [], currentUserId: '' }) }
}))

function response(index: number) {
  return { data: { total: 51, rows: [{ id: String(index), name: '第' + index + '页供应商', number: 'S00' + index, balance: 0 }] } }
}

async function render() {
  list.mockReset().mockImplementation(async ({ pageIndex }) => response(pageIndex))
  const wrapper = mount(SupplierList, { global: { plugins: [createPinia(), ElementPlus] } })
  await flushPromises()
  return wrapper
}

describe('supplier pagination', () => {
  it('allows another page click during loading and ignores the late response', async () => {
    const wrapper = await render()
    try {
      let complete!: (value: ReturnType<typeof response>) => void
      list.mockImplementationOnce(() => new Promise(resolve => { complete = resolve }))
      await wrapper.findAll('.el-pager li.number')[1].trigger('click')
      expect(wrapper.find('.el-pager .is-active').text()).toBe('2')
      expect(wrapper.get('.supplier-pager').element.closest('.el-loading-parent--relative')).toBeNull()
      await wrapper.findAll('.el-pager li.number')[2].trigger('click')
      await flushPromises()
      complete(response(2))
      await flushPromises()
      expect(list.mock.calls.map(([params]) => params.pageIndex)).toEqual([1, 2, 3])
      expect(wrapper.get('.el-pager .is-active').text()).toBe('3')
      expect(wrapper.get('.el-table__body').text()).toContain('第3页供应商')
    } finally {
      wrapper.unmount()
    }
  })

  it('uses explicit jump, Enter or page click, without submitting an unfinished jump on blur', async () => {
    const wrapper = await render()
    try {
      const input = wrapper.get('.page-jump input')
      await input.setValue('3')
      await input.trigger('blur')
      expect(list).toHaveBeenCalledTimes(1)
      await wrapper.findAll('.el-pager li.number')[1].trigger('click')
      await flushPromises()
      await input.setValue('3')
      await wrapper.get('.page-jump button').trigger('click')
      await flushPromises()
      await input.setValue('1')
      await input.trigger('keydown', { key: 'Enter' })
      await flushPromises()
      await input.setValue('4')
      await wrapper.get('.page-jump button').trigger('click')
      expect(list.mock.calls.map(([params]) => params.pageIndex)).toEqual([1, 2, 3, 1])
      expect((input.element as HTMLInputElement).value).toBe('1')
    } finally {
      wrapper.unmount()
    }
  })

  it('restores the last loaded page on request failure and supports retry', async () => {
    const wrapper = await render()
    const message = vi.spyOn(ElMessage, 'error')
    try {
      list.mockRejectedValueOnce(new Error('请求失败'))
      await wrapper.get('button.btn-next').trigger('click')
      await flushPromises()
      expect(message).toHaveBeenCalledWith('请求失败')
      expect(wrapper.get('.el-pager .is-active').text()).toBe('1')
      expect(wrapper.get('.el-table__body').text()).toContain('第1页供应商')
      await wrapper.get('button.btn-next').trigger('click')
      await flushPromises()
      expect(wrapper.get('.el-pager .is-active').text()).toBe('2')
    } finally {
      message.mockRestore()
      wrapper.unmount()
    }
  })
})
