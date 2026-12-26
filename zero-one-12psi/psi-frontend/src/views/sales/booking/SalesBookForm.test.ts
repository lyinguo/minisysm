import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElMessageBox, ElTable } from 'element-plus'
import SalesBookForm from './SalesBookForm.vue'

const { list, verify } = vi.hoisted(() => ({list: vi.fn(), verify: vi.fn()}))
vi.mock('@/apis/sales/booking/salesBookApi', () => ({
  default: {getSaleOrdersList: list, verifySaleOrders: verify}
}))
vi.mock('@/plugins/http', () => ({ useHttp: () => ({}) }))
vi.mock('./SalesBookDetailDialog.vue', () => ({ default: { template: '<div />' } }))
vi.mock('@/components/goodSearchConpoent/GoodSearchForm.vue', () => ({default: {template: '<div />'}}))
vi.mock('@/components/operationbuttons/OperationButtons.vue', () => ({default: {template: '<div />'}}))

describe('销售订单列表', () => {
  it('批量审核只处理同状态且未出库的订单，已全部出库的订单只保留详情', async () => {
    vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} unobserve() {} })
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const draft = {id:'draft', number:'SO1', customer:'buyer', customerName:'客户甲', state:0, examine:0, version:'v1'}
    const rows = [
      draft, {...draft, id:'approved', examine:1}, {...draft, id:'partial', examine:1, state:1},
      {...draft, id:'shipped', examine:1, state:2}, {...draft, id:'second', version:'v2'}
    ]
    list.mockResolvedValue({code:10000, data:{rows, total:rows.length}})
    verify.mockResolvedValue({code:10000})
    const wrapper = mount(SalesBookForm, {global:{plugins:[ElementPlus]}})
    try {
      await flushPromises()
      expect(wrapper.find('.op-row .el-dropdown').exists()).toBe(false)
      expect(wrapper.findAll('.op-row').map(row => row.findAll('button').map(b => b.text()))).toEqual([
        ['编辑 / 审核', '删除'], ['详情与出库'], ['详情与出库'], ['查看详情'], ['编辑 / 审核', '删除']
      ])
      const table = wrapper.getComponent(ElTable)
      const actions = async (...indices: number[]) => {
        table.vm.$emit('selection-change', indices.map(i => rows[i]))
        await flushPromises()
        return wrapper.findAll('.btn-join button').map(b => b.text())
      }
      expect(await actions(1)).toEqual(['反审核', '刷新'])
      expect(await actions(0, 1)).toEqual(['刷新'])
      expect(await actions(2)).toEqual(['刷新'])
      expect(await actions(3)).toEqual(['刷新'])
      await actions(0, 0)
      await wrapper.get('.btn-join button').trigger('click')
      await flushPromises()
      expect(confirm).not.toHaveBeenCalled()
      expect(verify).not.toHaveBeenCalled()
      await actions(0, 4)
      confirm.mockRejectedValueOnce('cancel')
      await wrapper.get('.btn-join button').trigger('click')
      await flushPromises()
      expect(verify).not.toHaveBeenCalled()
      expect(await actions(0, 4)).toEqual(['审核订单', '删除', '刷新'])
      await wrapper.get('.btn-join button').trigger('click')
      await flushPromises()
      expect(verify).toHaveBeenCalledWith({num:1, ids:['draft','second'], versions:{draft:'v1', second:'v2'}})
      expect(list).toHaveBeenCalledTimes(2)
    } finally {
      confirm.mockRestore()
      wrapper.unmount()
      vi.unstubAllGlobals()
    }
  })
})
