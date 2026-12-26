import { afterEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, ref } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'
import Index from './Index.vue'
import DetailDialog from './DetailDialog.vue'

const { list, detail } = vi.hoisted(() => ({list: vi.fn(), detail: vi.fn()}))
vi.mock('@/apis/warehouse/inventory/index', () => ({
  getInventoryList: list,
  getInventoryDetailList: detail,
  exportInventoryDetailExcel: vi.fn(),
  exportInventoryExcel: vi.fn()
}))
vi.mock('./SearchPopover.vue', () => ({default:{name:'InventorySearch', template:'<div />', emits:['search']}}))
vi.mock('@/components/normaltable/NormalTable.vue', () => ({default:{
  name:'StockTable', template:'<div />', props:['tabdata'], emits:['update:tabdata']
}}))

const dialog = {template:'<div><slot/><slot name="footer"/></div>'}
const global = {
  directives: {loading: {}},
  stubs: {ElButton: true, ElButtonGroup: true, ElDialog: dialog, ElInput:true, ElSelect:true, ElOption:true, ElDatePicker:true}
}
const rows = (totalStock: number, total = 45) => ({rows: [{id:'product',totalStock}], total})
afterEach(() => {vi.clearAllMocks()})

describe('inventory register lifecycle', () => {
  it('keeps applied filters on revisit, merges simultaneous reads, drops stale responses and clamps a removed page', async () => {
    const active = ref(true)
    let resolve!: (data: unknown) => void
    list.mockResolvedValueOnce(rows(1))
      .mockResolvedValueOnce(rows(2))
      .mockReturnValueOnce(new Promise(r => { resolve = r }))
      .mockResolvedValueOnce({ rows:[], total:10 })
      .mockResolvedValueOnce(rows(12,10))
    const wrapper = mount(defineComponent({
      components: {InventoryIndex: Index, PageBoundary:{template:'<section><slot /></section>'}},
      template:'<KeepAlive><PageBoundary v-if="active"><InventoryIndex /></PageBoundary></KeepAlive>',
      setup:()=>({active})
    }), {global})
    try {
      await flushPromises()
      const table = () => wrapper.getComponent({name:'StockTable'})
      const data = () => table().props('tabdata')
      const filter = wrapper.getComponent({name:'InventorySearch'})
      const applied = { warehouseId:['A'], stockState:1 }
      filter.vm.$emit('search', applied)
      filter.vm.$emit('search', applied)
      await flushPromises()
      expect(list).toHaveBeenCalledTimes(2)
      table().vm.$emit('update:tabdata', {pageIndex:2,pageSize:30})
      await flushPromises()
      expect(data().rows).toEqual([])
      expect(list).toHaveBeenCalledTimes(3)
      active.value = false
      await flushPromises()
      active.value = true
      await flushPromises()
      expect(list).toHaveBeenCalledTimes(5)
      expect(list).toHaveBeenNthCalledWith(4,{...applied,pageIndex:2,pageSize:30})
      resolve(rows(500))
      await flushPromises()
      expect(data().pageIndex).toBe(1)
      expect(data().rows[0].totalStock).toBe(12)
      expect(list).toHaveBeenLastCalledWith({...applied,pageIndex:1,pageSize:30})
    } finally { wrapper.unmount() }
  })

  it('retains only the latest matching warehouse and reports failures without leaving old balances', async () => {
    let fail!: (error: Error) => void
    list.mockReturnValueOnce(new Promise((_r, reject) => { fail = reject }))
      .mockResolvedValueOnce(rows(8))
      .mockRejectedValueOnce(new Error('read failed'))
      .mockResolvedValueOnce(rows(3))
    const wrapper = mount(Index,{global})
    try {
      const filter = wrapper.getComponent({name:'InventorySearch'})
      const data = () => wrapper.getComponent({name:'StockTable'}).props('tabdata')
      const query = {warehouseId:['B']}
      filter.vm.$emit('search',query)
      await flushPromises()
      fail(new Error('old failure'))
      await flushPromises()
      expect(data().rows[0].totalStock).toEqual(8)
      expect(wrapper.find('[role="alert"]').exists()).toBe(false)
      filter.vm.$emit('search',query)
      await flushPromises()
      expect(wrapper.find('[role="alert"]').exists()).toBe(true)
      expect(data().rows).toEqual([])
      filter.vm.$emit('search',query)
      await flushPromises()
      expect(data().rows[0].totalStock).toBe(3)
      expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    } finally {wrapper.unmount()}
  })

  it('sends actual ledger types, keeps scope while paging, and rejects results after closing a dialog', async () => {
    let resolve!: (value: unknown) => void
    detail.mockResolvedValueOnce({rows:[], total:0}).mockResolvedValueOnce({rows:[], total:60})
      .mockReturnValueOnce(new Promise(r => {resolve=r}))
      .mockResolvedValueOnce({rows:[{number:'New'}], total:1})
    const wrapper = mount(DetailDialog,{props:{visible:true,goodsData:{id:'goods',attrName:'red',warehouseIds:['W2']}},global})
    try {
      await flushPromises()
      const filters = wrapper.vm.getFormData()
      const query = {documentNumber:'  X1  ',documentTypes:['sell','swap','buy']}
      Object.assign(filters, query)
      await wrapper.get('.history-filters').trigger('submit')
      await flushPromises()
      const table = wrapper.getComponent({name:'StockTable'})
      table.vm.$emit('update:tabdata',{pageIndex:2,pageSize:20})
      expect(detail).toHaveBeenLastCalledWith(expect.objectContaining({
        documentNumber:'X1', documentTypes:['sell','swap','swapOut','swapEnter','buy'],
        goodsId:'goods', attrName:'red', warehouseIds:['W2'], pageIndex:2
      }))
      await wrapper.setProps({visible:false})
      await wrapper.setProps({visible:true,goodsData:{id:'new'}})
      await flushPromises()
      resolve({rows:[{number:'Old'}],total:40})
      await flushPromises()
      expect(detail).toHaveBeenLastCalledWith(expect.objectContaining({goodsId:'new',pageIndex:1}))
      expect(wrapper.vm.getTableData().rows).toEqual([{number:'New'}])
      expect(wrapper.vm.getSearchParams()?.documentTypes).toBeUndefined()
    } finally { wrapper.unmount() }
  })
})
