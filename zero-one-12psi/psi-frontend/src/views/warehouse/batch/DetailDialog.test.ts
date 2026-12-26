import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import DetailDialog from './DetailDialog.vue'

const calls = vi.hoisted(() => vi.fn())
vi.mock('@/apis/warehouse/batch/index', () => ({
  getBatchDetailList: calls, exportBatchDetailExcel: vi.fn()
}))
vi.mock('@/components/goodSearchConpoent/GoodSearchForm.vue', () => ({ default: { template: '<div />' } }))
vi.mock('@/components/normaltable/NormalTable.vue', () => ({
  default: { props: ['tabdata'], template: '<div>{{tabdata.rows}}</div>' }
}))

describe('批次流水', () => {
  it('重新打开时隔离旧批次响应，失败后可以重试且不沿用旧数据', async () => {
    const wrapper = mount(DetailDialog, {
      props: { visible: false, batchData: { batchIds: ['first'] } },
      global: { stubs: {
        ElDialog: { template: '<div><slot /></div>' },
        ElAlert: { template: '<div><slot /></div>' },
        ElButton: { template: '<button><slot /></button>' }
      } }
    })
    try {
      await wrapper.setProps({ visible: true })
      await flushPromises()
      await wrapper.setProps({ visible: false })
      await wrapper.setProps({ visible: true, batchData: { batchIds: ['second'] } })
      await flushPromises()
      expect(calls.mock.calls.map(c => c[0].pid)).toEqual([['first'], ['second']])
      calls.mock.calls[1][2](new Error('timeout'))
      await flushPromises()
      await wrapper.get('button').trigger('click')
      expect(calls.mock.calls[2][0].pid).toEqual(['second'])
      calls.mock.calls[2][1]({ rows: ['second'], total: 1 })
      calls.mock.calls[0][1]({ rows: ['first'], total: 1 })
      await flushPromises()
      expect(wrapper.text()).toContain('second')
      expect(wrapper.text()).not.toContain('first')
    } finally {
      wrapper.unmount()
    }
  })
})
