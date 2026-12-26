import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import DetailDialog from './DetailDialog.vue'

const calls = vi.hoisted(() => vi.fn())
vi.mock('@/apis/warehouse/batch/index', () => ({
  getBatchDetailList: calls, exportBatchDetailExcel: vi.fn()
}))
vi.mock('@/components/normaltable/NormalTable.vue', () => ({
  default: { name: 'TableStub', props: ['tabdata', 'tabdatacolumns'], template: '<div>{{tabdata.rows}}</div>' }
}))

function setup() {
  return mount(DetailDialog, {
    props: { visible: true, batchData: { batchIds: ['first'], warehouseIds: ['W1'] } },
    global: {
      directives: { loading: {} },
      stubs: {
        ElDialog: { template: '<div><slot /><slot name="footer" /></div>' },
        ElButton: { template: '<button><slot /></button>' },
        ElInput: true, ElSelect: true, ElOption: true, ElDatePicker: true
      }
    }
  })
}

afterEach(() => { calls.mockReset() })

describe('批次流水', () => {
  it('重新打开时隔离旧批次响应，失败后可以重试且不沿用旧数据', async () => {
    let resolve!: (v: unknown) => void
    calls.mockReturnValueOnce(new Promise(r => { resolve = r }))
      .mockRejectedValueOnce(new Error('timeout'))
      .mockResolvedValueOnce({ rows: ['second'], total: 1 })
    const wrapper = setup()
    try {
      await wrapper.setProps({ visible: false })
      await wrapper.setProps({ visible: true, batchData: { batchIds: ['second'] } })
      await flushPromises()
      expect(calls.mock.calls.map(c => c[0].pid)).toEqual([['first'], ['second']])
      await wrapper.findAll('button').find(b => b.text() === '重新加载')!.trigger('click')
      expect(calls.mock.calls[2][0].pid).toEqual(['second'])
      resolve({ rows: ['first'], total: 1 })
      await flushPromises()
      expect(wrapper.text()).toContain('second')
      expect(wrapper.text()).not.toContain('first')
    } finally { wrapper.unmount() }
  })

  it('按仓库和批次查询，翻页保留筛选，清空仅清除流水筛选', async () => {
    calls.mockResolvedValue({ rows: [], total: 60 })
    const wrapper = setup()
    try {
      await flushPromises()
      const select = wrapper.getComponent({ name: 'ElSelect' })
      select.vm.$emit('update:modelValue', ['swap', 'buy'])
      await wrapper.get('.history-filters').trigger('submit')
      await flushPromises()
      const table = wrapper.getComponent({ name: 'TableStub' })
      table.vm.$emit('update:tabdata', { pageIndex: 2, pageSize: 20 })
      expect(calls).toHaveBeenLastCalledWith(expect.objectContaining({
        pid: ['first'], warehouseIds: ['W1'], type: ['swap', 'swapOut', 'swapEnter', 'buy'], pageIndex: 2
      }))
      await wrapper.findAll('button').find(b => b.text() === '重置')!.trigger('click')
      expect(calls).toHaveBeenLastCalledWith(expect.objectContaining({
        pid: ['first'], warehouseIds: ['W1'], type: undefined, pageIndex: 1
      }))
      const amount = table.props('tabdatacolumns').find((col: { prop: string }) => col.prop === 'nums')
      expect(amount.formatter({ info: '减少', nums: 2 })).toBe('-2')
      expect(amount.formatter({ info: '增加', nums: 2 })).toBe('+2')
    } finally { wrapper.unmount() }
  })
})
