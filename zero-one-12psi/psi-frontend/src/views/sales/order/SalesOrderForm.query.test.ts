import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import ElementPlus, { ElDatePicker, ElTable, ElMessageBox } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
const api = vi.hoisted(() => ({ getSaleList: vi.fn(),checkSales:vi.fn(),examineSales:vi.fn() }))
vi.mock('@/apis/sales/order', () => ({ saleOrderApi: api }))
vi.mock('./SalesOrderDetailDialog.vue', () => ({ default: { template: '<div />' } }))
import SalesOrderForm from './SalesOrderForm.vue'

function page(name = '真实销售客户', total = 12) {
  return { code: 10000, data: { total, rows: [{ id: name, version: 'a'.repeat(64), customer: 'customer-id', customerName: name, frame: 'frame-id', frameName: '测试组织', number: name + '-单据', time: '2026-11-15 12:00:00', total: 100, actual: 100, money: 0, cost: 0, examine: 0, check: 0, nucleus: 0, cse: 3, invoice: 3 }] } }
}
function render() { return mount(SalesOrderForm, { global: { plugins: [createPinia(), [ElementPlus, { locale: zhCn }]], stubs: {ElPopover:{template:'<div><slot name="reference" /><slot /></div>'}} } }) }

describe('sales document queries', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    api.checkSales.mockReset().mockResolvedValue({code:10000})
    api.examineSales.mockReset().mockResolvedValue({code:10000})
    api.getSaleList.mockReset().mockResolvedValue(page())
    vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} unobserve() {} })
  })
  it('shows the next task by row state and only allows deletion of editable drafts', async () => {
    const result = page('draft', 4)
    const first = result.data.rows[0]!
    result.data.rows.push(
      {...first, id: 'checked', check: 1},
      {...first, id: 'posted', check: 1, examine: 1},
      {...first, id: 'settled', check: 1, examine: 1, nucleus: 2}
    )
    api.getSaleList.mockResolvedValueOnce(result)
    const wrapper = render()
    try {
      await flushPromises()
      expect(wrapper.findAll('.op-row').map(item => item.findAll('button').map(button => button.text()))).toEqual([
        ['去核对', '删除'], ['去审核出库'], ['查看出库与收款'], ['已结清 · 详情']
      ])
    } finally { wrapper.unmount() }
  })
  it('offers only valid actions for each selection and removes empty financial drill-downs', async () => {
    const result = page('draft', 3)
    const first = result.data.rows[0]!
    result.data.rows.push(
      {...first, id: 'checked', check: 1},
      {...first, id: 'posted', check: 1, examine: 1, nucleus: 2, cse: 0, invoice: 2}
    )
    api.getSaleList.mockResolvedValueOnce(result)
    const wrapper = render()
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('已核销')
      expect(wrapper.text()).not.toContain('核销金额')
      expect(wrapper.find('.mini-trigger').exists()).toBe(false)
      const table = wrapper.getComponent(ElTable)
      const actions = async (...indices: number[]) => {
        table.vm.$emit('selection-change', indices.map(i => table.props('data')![i]))
        await flushPromises()
        return wrapper.findAll('.btn-join button').map(b => b.text())
      }
      expect(await actions(0)).toEqual(['核对', '删除', '刷新'])
      expect(await actions(1)).toEqual(['审核', '反核对', '刷新'])
      expect(await actions(2)).toEqual(['反审核', '刷新'])
      expect(await actions(0, 1)).toEqual(['核对', '反核对', '刷新'])
      expect(await actions(1, 2)).toEqual(['刷新'])
      expect(wrapper.text()).toContain('请选择审核状态相同的销售单')
    } finally { wrapper.unmount() }
  })
  it('uses server totals and displays page two without slicing it again', async () => {
    const wrapper = render()
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('共 12 条')
      api.getSaleList.mockResolvedValueOnce(page('第二页客户'))
      await wrapper.find('button.btn-next').trigger('click')
      await flushPromises()
      expect(api.getSaleList).toHaveBeenLastCalledWith(expect.objectContaining({ pageIndex: 2 }))
      expect(wrapper.text()).toContain('第二页客户')
    } finally { wrapper.unmount() }
  })
  it('queries the whole dataset with customer, dates and status, and refresh retains applied filters', async () => {
    const wrapper = render()
    try {
      await flushPromises()
      await wrapper.find('input[placeholder="输入客户名称或编号"]').setValue(' 测试客户 ')
      expect(wrapper.findComponent(ElDatePicker).exists()).toBe(false)
      await wrapper.findAll('button').find(button => button.text() === '更多筛选')!.trigger('click')
      wrapper.findComponent(ElDatePicker).vm.$emit('update:modelValue', ['2026-11-15', '2026-11-15'])
      await wrapper.findAll('button').find(button => button.text() === '收起筛选')!.trigger('click')
      expect(wrapper.text()).toContain('更多筛选（已选 1 项）')
      await wrapper.find('form.document-search').trigger('submit')
      await flushPromises()
      const expected = { customer: '测试客户', startTime: '2026-11-15T00:00:00', endTime: '2026-11-15T23:59:59.999999', pageIndex: 1 }
      expect(api.getSaleList).toHaveBeenLastCalledWith(expect.objectContaining(expected))
      await wrapper.find('input[placeholder="输入客户名称或编号"]').setValue('尚未提交的新条件')
      await wrapper.findAll('button').find(button => button.text() === '刷新')!.trigger('click')
      await flushPromises()
      expect(api.getSaleList).toHaveBeenLastCalledWith(expect.objectContaining(expected))
      await wrapper.findAll('button').find(button => button.text() === '重置')!.trigger('click')
      await flushPromises()
      expect(api.getSaleList).toHaveBeenLastCalledWith(expect.objectContaining({ customer: undefined, startTime: undefined, endTime: undefined }))
    } finally { wrapper.unmount() }
  })
  it('shows a retryable error rather than substituting demonstration documents', async () => {
    api.getSaleList.mockRejectedValueOnce(new Error('服务暂时不可用'))
    const wrapper = render()
    try {
      await flushPromises()
      expect(wrapper.text()).toContain('服务暂时不可用')
      expect(wrapper.text()).not.toContain('XSD251030')
      await wrapper.findAll('button').find(button => button.text() === '重新加载')!.trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('真实销售客户')
      expect(wrapper.find('.el-alert--error').exists()).toBe(false)
    } finally { wrapper.unmount() }
  })
  it('does not let a slower previous query overwrite the latest search', async () => {
    let resolveFirst!: (value: ReturnType<typeof page>) => void
    api.getSaleList.mockImplementationOnce(() => new Promise(resolve => { resolveFirst = resolve }))
    const wrapper = render()
    try {
      await flushPromises()
      api.getSaleList.mockResolvedValueOnce(page('最新查询客户'))
      await wrapper.find('form.document-search').trigger('submit')
      await flushPromises()
      resolveFirst(page('过期查询客户'))
      await flushPromises()
      expect(wrapper.text()).toContain('最新查询客户')
      expect(wrapper.text()).not.toContain('过期查询客户')
    } finally { wrapper.unmount() }
  })
  it('returns to a valid page when the matching dataset shrinks', async () => {
    api.getSaleList.mockResolvedValueOnce(page()).mockResolvedValue(page('剩余单据', 1))
    const wrapper = render()
    try {
      await flushPromises()
      await wrapper.find('button.btn-next').trigger('click')
      await flushPromises()
      expect(api.getSaleList.mock.calls.map(call => call[0].pageIndex)).toEqual([1, 2, 1])
      expect(wrapper.text()).toContain('剩余单据')
    } finally { wrapper.unmount() }
  })
  it('submits the complete displayed selection and its versions, including mixed states', async () => {
    const data=page();data.data.rows.push({...data.data.rows[0],id:'second-sale',version:'b'.repeat(64),check:1})
    api.getSaleList.mockResolvedValue(data)
    const wrapper=render()
    try {await flushPromises();const table=wrapper.findComponent(ElTable);table.vm.$emit('selection-change',table.props('data'));await flushPromises();await wrapper.findAll('.btn-join button').find(button=>button.text()==='核对')!.trigger('click');await flushPromises();expect(api.checkSales).toHaveBeenCalledWith(['真实销售客户','second-sale'],true,{'真实销售客户':'a'.repeat(64),'second-sale':'b'.repeat(64)})}finally{wrapper.unmount()}
  })
  it('refuses the complete selection when one displayed version is missing', async () => {
    const data=page();data.data.rows[0]!.check=1;data.data.rows.push({...data.data.rows[0],id:'missing-version',version:''});api.getSaleList.mockResolvedValue(data)
    const wrapper=render()
    try {await flushPromises();const table=wrapper.findComponent(ElTable);table.vm.$emit('selection-change',table.props('data'));await flushPromises();await wrapper.findAll('.btn-join button').find(button=>button.text()==='审核')!.trigger('click');await flushPromises();expect(api.examineSales).not.toHaveBeenCalled();expect(ElMessageBox.confirm).not.toHaveBeenCalled()}finally{wrapper.unmount()}
  })
  it('does not reread and bless versions after a stale batch refusal', async () => {
    api.checkSales.mockResolvedValue({code:9995,message:'stale selected sales'})
    const wrapper=render()
    try {await flushPromises();const table=wrapper.findComponent(ElTable);table.vm.$emit('selection-change',table.props('data'));await flushPromises();api.getSaleList.mockClear();await wrapper.findAll('.btn-join button').find(button=>button.text()==='核对')!.trigger('click');await flushPromises();expect(api.checkSales).toHaveBeenCalledTimes(1);expect(api.getSaleList).not.toHaveBeenCalled()}finally{wrapper.unmount()}
  })
  it('cancels a delayed batch confirmation when the list refreshes', async () => {
    let confirm!:(v:any)=>void;vi.mocked(ElMessageBox.confirm).mockImplementation(()=>new Promise(resolve=>{confirm=resolve}))
    const wrapper=render()
    try {await flushPromises();const table=wrapper.findComponent(ElTable);table.vm.$emit('selection-change',table.props('data'));await flushPromises();await wrapper.findAll('.btn-join button').find(button=>button.text()==='核对')!.trigger('click');await wrapper.findAll('button').find(b=>b.text()==='刷新')!.trigger('click');await flushPromises();confirm('confirm');await flushPromises();expect(api.checkSales).not.toHaveBeenCalled()}finally{wrapper.unmount()}
  })

})
