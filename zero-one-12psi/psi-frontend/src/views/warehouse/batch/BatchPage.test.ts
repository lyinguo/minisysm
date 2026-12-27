import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import BatchPage from './Index.vue'
import { serviceBusyError } from '@/apis/serviceBusy'
import { AxiosHeaders } from 'axios'

const list = vi.hoisted(() => vi.fn())
vi.mock('@/apis/warehouse/batch/index', () => ({ getBatchList: list, exportBatchExcel: vi.fn() }))
vi.mock('./SearchPopover.vue', () => ({ default: {
  name: 'BatchSearch', template: '<div />', emits: ['search']
} }))
vi.mock('./DetailDialog.vue', () => ({ default: { template: '<div />' } }))
vi.mock('@/components/normaltable/NormalTable.vue', () => ({ default: {
  name: 'BatchTable', template: '<div />', props: ['tabdata'], emits: ['update:tabdata']
} }))

function setup() {
  const wrapper = mount(BatchPage, {
    global: {
      directives: { loading: {} },
      stubs: { ElButton: { template: '<button><slot /></button>' }, ElButtonGroup: { template: '<div><slot /></div>' } }
    }
  })
  const table = wrapper.getComponent({ name: 'BatchTable' })
  const filter = wrapper.getComponent({ name: 'BatchSearch' })
  return { wrapper, table, filter }
}

afterEach(() => { list.mockReset() })

describe('批次查询', () => {
  it('繁忙时清空旧库存并保留筛选，手动重试恢复列表', async () => {
    list.mockResolvedValueOnce({ rows: [{ id: 'old' }], total: 1 })
      .mockRejectedValueOnce(await serviceBusyError({
        status: 503, statusText: 'Service Unavailable', headers: { 'retry-after': '4' },
        config: { headers: new AxiosHeaders() }, data: { message: '库存查询繁忙，请稍后重试' }
      }))
      .mockResolvedValueOnce({ rows: [{ id: 'current' }], total: 1 })
    const { wrapper, table, filter } = setup()
    try {
      await flushPromises()
      filter.vm.$emit('search', { batchNumber: 'B' })
      await flushPromises()
      expect(table.props('tabdata').rows).toEqual([])
      expect(wrapper.get('[role="alert"]').text()).toContain('库存查询繁忙，请在 4 秒后重试')
      expect(list).toHaveBeenCalledTimes(2)
      await wrapper.findAll('button').find(b => b.text() === '刷新')!.trigger('click')
      await flushPromises()
      expect(list).toHaveBeenLastCalledWith({ batchNumber: 'B', pageIndex: 1, pageSize: 30 })
      expect(table.props('tabdata').rows[0].id).toBe('current')
      expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    } finally { wrapper.unmount() }
  })
  it('每页条数改变后保留仓库筛选，页码由表格决定，旧页返回不影响最后一次搜索', async () => {
    let release!: (value: unknown) => void
    const initial = { rows: [{ id: 'old' }], total: 75 }
    list.mockResolvedValueOnce(initial)
      .mockResolvedValueOnce(initial)
      .mockResolvedValueOnce(initial)
      .mockReturnValueOnce(new Promise(r => { release = r }))
      .mockResolvedValueOnce({ rows: [{ id: 'new' }], total: 1 })
    const { wrapper, table, filter } = setup()
    try {
      await flushPromises()
      const scope = { warehouseIds: ['WH1'], batchState: 0 }
      filter.vm.$emit('search', scope)
      await flushPromises()
      table.vm.$emit('update:tabdata', { pageIndex: 1, pageSize: 20 })
      await flushPromises()
      table.vm.$emit('update:tabdata', { pageIndex: 3, pageSize: 20 })
      expect(list).toHaveBeenLastCalledWith({ ...scope, pageIndex: 3, pageSize: 20 })
      expect(table.props('tabdata').rows).toEqual([])
      filter.vm.$emit('search', { batchNumber: 'current' })
      filter.vm.$emit('search', { batchNumber: 'current' })
      expect(list).toHaveBeenCalledTimes(5)
      expect(list).toHaveBeenLastCalledWith({ batchNumber: 'current', pageIndex: 1, pageSize: 20 })
      release(initial)
      await flushPromises()
      expect(table.props('tabdata').rows[0].id).toBe('new')
    } finally { wrapper.unmount() }
  })

  it('刷新失败清空数据，重试恢复属性层和批次层的流水编号', async () => {
    const batches = [{ batchNumber: 'B', batchDocuments: [{ batchId: 'one' }, { batchId: 'two' }] }]
    const record = { id: 'P', attrBatches: [{ attrName: 'red', batches }] }
    list.mockResolvedValueOnce({ rows: [record], total: 1 })
      .mockRejectedValueOnce(new Error('network'))
      .mockResolvedValueOnce({ rows: [record], total: 1 })
    const { wrapper, table } = setup()
    try {
      await flushPromises()
      const refresh = wrapper.findAll('button').find(b => b.text() === '刷新')!
      await refresh.trigger('click')
      await flushPromises()
      expect(wrapper.find('[role="alert"]').exists()).toBe(true)
      expect(table.props('tabdata').rows).toEqual([])
      await refresh.trigger('click')
      await flushPromises()
      expect(wrapper.find('[role="alert"]').exists()).toBe(false)
      const row = table.props('tabdata').rows[0]
      for (const level of [row, row.children[0], row.children[0].children[0]]) {
        expect(level.batchIds).toEqual(['one', 'two'])
      }
    } finally { wrapper.unmount() }
  })
})
