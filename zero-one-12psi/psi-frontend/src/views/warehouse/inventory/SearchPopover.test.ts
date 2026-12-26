import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElSelectV2 } from 'element-plus'
import SearchPopover from './SearchPopover.vue'

const fetchWarehouses = vi.hoisted(() => vi.fn())
vi.mock('@/apis/basicdata/warehouse', () => ({ WarehouseAPI: {getWarehouseList: fetchWarehouses} }))
vi.mock('@/apis/assistantdata/productCategory', () => ({ getCategoryTree: async () => ({ data: [] }) }))
vi.mock('@/components/goodSearchConpoent/GoodSearchForm.vue', () => ({ default: {
  name: 'GoodsFilter', template: '<div />', emits: ['search', 'reset']
} }))

const first = { id: 'a', name: '东仓', number: 'W01' }
const second = { id: 'b', name: '西仓', number: 'W02' }
function setup() {
  const wrapper = mount(SearchPopover, {global: {plugins:[ElementPlus]}})
  const select = wrapper.getComponent(ElSelectV2)
  return { wrapper, select, query: select.props('remoteMethod')! }
}

afterEach(() => { fetchWarehouses.mockReset() })

describe('库存仓库搜索', () => {
  it('opens one page only and fetches more on request', async () => {
    const { wrapper, select, query } = setup()
    try {
      expect(fetchWarehouses).not.toHaveBeenCalled()
      fetchWarehouses.mockResolvedValueOnce({data: {rows: [first], total: 19000}})
      await Promise.all([query(''), query('')])
      await query('  ')
      await flushPromises()
      expect(fetchWarehouses).toHaveBeenCalledExactlyOnceWith({pageIndex: 1, pageSize: 50})
      expect(select.props('options')).toEqual([{value: 'a', label: '东仓 · W01'}])
      select.vm.$emit('change', 'a')
      select.vm.$emit('change', undefined)
      expect(wrapper.emitted().search).toEqual([[{warehouseId: ['a']}], [{}]])
      wrapper.getComponent({name: 'GoodsFilter'}).vm.$emit('search', {stockState:0})
      expect(wrapper.emitted().search?.at(-1)).toEqual([{stockState:0}])
    } finally { wrapper.unmount() }
  })

  it('merges matching names and numbers while rejecting a stale response', async () => {
    let resolve!: (value: unknown) => void
    fetchWarehouses.mockReturnValueOnce(new Promise(r => {resolve = r}))
      .mockResolvedValueOnce({data: {rows: [second], total: 1}})
      .mockResolvedValueOnce({data: {rows: [second], total: 1}})
    const { wrapper, select, query } = setup()
    try {
      void query('')
      await query('W02')
      resolve({data: {rows:[first], total:1}})
      await flushPromises()
      expect(fetchWarehouses).toHaveBeenCalledWith(expect.objectContaining({name:'W02'}))
      expect(fetchWarehouses).toHaveBeenCalledWith(expect.objectContaining({number:'W02'}))
      expect(select.props('options')).toEqual([{value:'b', label:'西仓 · W02'}])
    } finally { wrapper.unmount() }
  })
})
