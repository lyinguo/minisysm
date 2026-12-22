import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { expect, it, vi } from 'vitest'
import Warehouse from './Warehouse.vue'

const query = vi.hoisted(() => vi.fn())
vi.mock('@/apis/basicdata/warehouse', () => ({ WarehouseAPI: { getWarehouseList: query } }))

it('matches name or number, deduplicates, and ignores a late initial list', async () => {
  let finishInitial!: () => void
  const common = { id: 'both', name: '北仓', number: 'N-1' }
  const byNumber = { id: 'id-2', name: '东仓', number: 'N-2' }
  query.mockImplementationOnce(() => new Promise(resolve => {
    finishInitial = () => resolve({ data: { rows: [] } })
  }))
  query.mockResolvedValueOnce({ data: { rows: [common] } })
  query.mockResolvedValueOnce({ data: { rows: [common, byNumber] } })
  const wrapper = mount(Warehouse, { global: { plugins: [ElementPlus] } })
  try {
    await wrapper.get('input').setValue(' N ')
    await wrapper.get('input').trigger('keyup.enter')
    await flushPromises()
    finishInitial()
    await flushPromises()
    expect(query.mock.calls.map(([q]) => [q.name, q.number])).toEqual([
      [undefined, undefined], ['N', undefined], [undefined, 'N']
    ])
    const rows = wrapper.findAll('.el-table__row')
    expect(rows).toHaveLength(2)
    await rows[1].trigger('click')
    expect(wrapper.emitted('confirm')?.[0][0]).toMatchObject({ id: 'id-2', name: '东仓' })
  } finally {
    wrapper.unmount()
  }
})
