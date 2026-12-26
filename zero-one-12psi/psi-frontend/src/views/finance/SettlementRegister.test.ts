import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElDropdown, ElPagination } from 'element-plus'
import Register from './SettlementRegister.vue'

vi.mock('@/utils/reportMappers', () => ({ downloadExportBlob: vi.fn() }))
const api = { list: vi.fn(), export: vi.fn() }
const page = (number: string, total = 1) => ({ rows: [{ id: number, number, examine: 0 }], total })

async function setup() {
  const wrapper = mount(Register, {
    props: { type: 'payment', register: true, api, busy: false },
    global: { plugins: [ElementPlus] }
  })
  await flushPromises()
  return wrapper
}

describe('收付款查单', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    api.list.mockResolvedValue(page('A', 11))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('翻页与导出沿用已查询的条件，重置后回到第一页', async () => {
    const wrapper = await setup()
    try {
      const field = wrapper.get('input[placeholder="供应商名称或编号"]')
      await field.setValue('查询目标')
      await wrapper.get('form').trigger('submit')
      await flushPromises()
      await field.setValue('尚未查询')
      wrapper.getComponent(ElPagination).vm.$emit('current-change', 2)
      await flushPromises()
      expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ supplier: '查询目标', pageIndex: 2 }))
      wrapper.getComponent(ElDropdown).vm.$emit('command', 'detail')
      await flushPromises()
      expect(api.export).toHaveBeenCalledWith('detail', expect.objectContaining({ supplier: '查询目标' }))
      await wrapper.findAll('button').find(button => button.text() === '重置')!.trigger('click')
      expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ supplier: '', pageIndex: 1 }))
    } finally { wrapper.unmount() }
  })

  it('删除末页最后一张草稿后回到有效页，查询失败后不展示旧单据', async () => {
    const wrapper = await setup()
    try {
      api.list.mockResolvedValueOnce({ rows: [], total: 10 }).mockResolvedValueOnce(page('最新草稿', 10))
      wrapper.getComponent(ElPagination).vm.$emit('current-change', 2)
      await flushPromises()
      expect(api.list).toHaveBeenLastCalledWith(expect.objectContaining({ pageIndex: 1 }))
      expect(wrapper.text()).toContain('最新草稿')
      api.list.mockRejectedValueOnce(new Error('查询暂时失败'))
      await wrapper.get('form').trigger('submit')
      await flushPromises()
      expect(wrapper.text()).toContain('查询暂时失败')
      expect(wrapper.text()).not.toContain('最新草稿')
      expect(wrapper.text()).not.toContain('查看 / 处理')
    } finally { wrapper.unmount() }
  })
})
