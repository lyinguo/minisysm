import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ElementPlus, { ElSelect, ElMessageBox } from 'element-plus'
const mocks = vi.hoisted(() => ({ sources: vi.fn(), sourceDocument: vi.fn(), preview: vi.fn(), list: vi.fn(), document: vi.fn(), save: vi.fn(), remove: vi.fn(), accounts: vi.fn(), review: vi.fn(), post: vi.fn(), sourceOptions: vi.fn() }))
vi.mock('@/apis/sales/order', () => ({ saleOrderApi: { getDocument: mocks.sourceDocument, getGenerateReturnData: mocks.preview } }))
vi.mock('@/apis/sales/returnDraft', () => ({ returnDraftApi: mocks }))
import { tabMemory } from '@/composables/useTabMemory'
import { documentNavigationKey, type DocumentNavigation } from '@/composables/useDocumentNavigation'
import Workspace from './SalesReturnWorkspace.vue'
const source = 'a'.repeat(32), identifier = 'b'.repeat(32), sourceVersion = 'c'.repeat(64)
function document() { return { version: 'd'.repeat(64), sourceVersion, header: { id: identifier, source, sourceNumber: 'QA-SOURCE', customer: 'customer', customerName: 'QA customer', number: 'QA-RETURN', timeText: '2026-11-16 12:00:00', money: 0, cost: 0, examine: 0, check: 0, nucleus: 0, data: 'saved remark' }, items: [{ id: 'line-id', source: 'source-line', goodsName: 'QA goods', warehouseName: 'QA warehouse', unit: 'unit', nums: 1, price: 100, tpt: 113, serial: '[]' }] } }
function workspaceNavigation(parentPath = '') {
  return Object.assign(vi.fn<DocumentNavigation>(), {
    inPlace: true, embedded: !!parentPath, parentPath, back: vi.fn(async () => !!parentPath)
  })
}
async function render(query = '', memory = new Map(), navigation?: DocumentNavigation) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/sales-return', name: 'SalesReturn', component: { template: '<div />' } }] })
  await router.push('/sales-return' + query)
  const provide = { [tabMemory as symbol]: memory, ...(navigation && { [documentNavigationKey]: navigation }) }
  const wrapper = mount(Workspace, { global: { provide, plugins: [router, ElementPlus] } })
  await flushPromises(); return wrapper
}
async function button(wrapper: Awaited<ReturnType<typeof render>>, label: string) { await wrapper.findAll('button').find(item => item.text() === label)!.trigger('click'); await flushPromises() }
describe('actual sales return draft workspace', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    vi.clearAllMocks()
    vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} unobserve() {} })
    mocks.sources.mockResolvedValue({ total: 1, rows: [{ id: source, number: 'QA-SOURCE', customerName: 'QA customer', actual: 226, returnState: 'available' }] })
    mocks.sourceDocument.mockResolvedValue({ code: 10000, data: { version: sourceVersion, header: { customerName: 'QA customer' } } })
    mocks.preview.mockResolvedValue({ code: 10000, data: { source, sourceVersion, sourceNumber: 'QA-SOURCE', customer: 'customer', items: [{ source: 'source-line', goodsName: 'QA goods', warehouseName: 'QA warehouse', unit: 'unit', available: 2, nums: 2, price: 100, tpt: 226 }] } })
    mocks.list.mockResolvedValue({ total: 0, rows: [] })
    mocks.document.mockResolvedValue(document())
    mocks.save.mockResolvedValue(identifier)
    mocks.accounts.mockResolvedValue([])
    mocks.review.mockResolvedValue(1)
    mocks.post.mockResolvedValue(1)
    mocks.sourceOptions.mockResolvedValue({ version: 'd'.repeat(64), sourceVersion, items: [{ source: 'source-line', serialRequired: false, availableSerials: [] }] })
  })
  it('在工作区内开退货单，查看原销售单时保留输入，关闭时保留列表筛选', async () => {
    const navigation = workspaceNavigation()
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('cancel')
      .mockResolvedValueOnce('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const wrapper = await render('', new Map(), navigation)
    try {
      const filter = 'input[aria-label="来源销售单编号"]'
      await wrapper.get(filter).setValue('QA-SOURCE')
      await button(wrapper, '开退货单')
      const panel = wrapper.get('.sales-return-panel')
      expect(panel.get('h2').text()).toBe('新建销售退货单')
      expect(wrapper.get('.el-tabs').attributes('style')).toContain('display: none')
      const note = 'input[aria-label="退货备注"]'
      await panel.get(note).setValue('部分退货')
      await panel.get('.source-caption button').trigger('click')
      await flushPromises()
      expect(navigation).toHaveBeenCalledWith(expect.objectContaining({
        path: '/sales-order-report', query: { sale: source, number: 'QA-SOURCE', resumeReturn: '1' }
      }), undefined)
      expect(confirm).not.toHaveBeenCalled()
      await button(wrapper, '返回销售单列表')
      expect(wrapper.get<HTMLInputElement>(note).element.value).toBe('部分退货')
      await button(wrapper, '关闭')
      expect(confirm).toHaveBeenCalledTimes(2)
      expect(wrapper.find('.sales-return-panel').exists()).toBe(false)
      expect(wrapper.get<HTMLInputElement>(filter).element.value).toBe('QA-SOURCE')
      expect(mocks.save).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('从列表查看原销售单时不恢复退货表单，返回后刷新已有记录', async () => {
    mocks.sources.mockResolvedValueOnce({ total: 1, rows: [{ id: source, number: 'QA-SOURCE', returnState: 'missing' }] })
    const navigation = workspaceNavigation()
    const wrapper = await render('', new Map(), navigation)
    try {
      await button(wrapper, '查看原销售单')
      expect(navigation).toHaveBeenCalledWith(expect.objectContaining({
        path: '/sales-order-report', query: { sale: source, number: 'QA-SOURCE' }
      }), expect.any(Function))
      await navigation.mock.calls[0][1]?.()
      expect(mocks.sources).toHaveBeenCalledTimes(2)
      expect(mocks.preview).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('从原销售单进入已保存退货单，关闭时恢复上层原单', async () => {
    const navigation = workspaceNavigation('/sales-order-report')
    const wrapper = await render('?draft=' + identifier, new Map(), navigation)
    try {
      expect(wrapper.get('.sales-return-panel h2').text()).toBe('销售退货单详情')
      await button(wrapper, '返回原单')
      expect(navigation.back).toHaveBeenCalledTimes(1)
      expect(mocks.save).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('opens only the current list and reads it again on switching back', async () => {
    const wrapper = await render()
    try {
      expect(mocks.sources).toHaveBeenCalledTimes(1)
      expect(mocks.list).not.toHaveBeenCalled()
      const tabs = wrapper.findAll('[role="tab"]')
      await tabs[1].trigger('click')
      await flushPromises()
      expect(mocks.list).toHaveBeenCalledTimes(1)
      await tabs[0].trigger('click')
      await flushPromises()
      expect(mocks.sources).toHaveBeenCalledTimes(2)
    } finally { wrapper.unmount() }
  })
  it('restores unsaved inputs only after fresh source validation, without creating a return', async () => {
    const memory = new Map()
    const first = await render('', memory)
    await button(first, '开退货单')
    await first.get('input[aria-label="退货数量 QA goods"]').setValue('2')
    await first.get('input[aria-label="计划退款金额"]').setValue('25')
    first.unmount()
    const second = await render('', memory)
    try {
      expect(mocks.preview).toHaveBeenCalledTimes(2)
      expect(second.get<HTMLInputElement>('input[aria-label="退货数量 QA goods"]').element.value).toBe('2')
      expect(second.get<HTMLInputElement>('input[aria-label="计划退款金额"]').element.value).toBe('25')
      expect(second.text()).toContain('请选择退款账户')
      expect(mocks.save).not.toHaveBeenCalled()
    } finally { second.unmount() }
    mocks.preview.mockResolvedValue({ code: 10000, data: { source, sourceVersion, sourceNumber: 'QA-SOURCE',
      items: [{ source: 'source-line', goodsName: 'QA goods', available: 1, nums: 2, tpt: 226 }] } })
    const third = await render('', memory)
    try {
      expect(third.get<HTMLInputElement>('input[aria-label="退货数量 QA goods"]').element.value).toBe('1')
      expect(third.get<HTMLInputElement>('input[aria-label="计划退款金额"]').element.value).toBe('0')
      expect(mocks.save).not.toHaveBeenCalled()
    } finally { third.unmount() }
  })
  it('discards cached edits if the draft has since been checked by another user', async () => {
    const memory = new Map()
    const first = await render('?draft=' + identifier, memory)
    await first.get('input[aria-label="计划退款金额"]').setValue('25')
    first.unmount()
    const checked = document()
    checked.header.check = 1
    checked.version = 'e'.repeat(64)
    mocks.document.mockResolvedValue(checked)
    const second = await render('?draft=' + identifier, memory)
    try {
      expect(mocks.document).toHaveBeenCalledTimes(2)
      expect(mocks.sources).not.toHaveBeenCalled()
      expect(second.text()).toContain('反核对退货单')
      expect(second.get<HTMLInputElement>('input[aria-label="计划退款金额"]').element.value).toBe('0')
      expect(mocks.save).not.toHaveBeenCalled()
      expect(mocks.review).not.toHaveBeenCalled()
    } finally { second.unmount() }
  })
  it('shows why an unposted historical sale cannot start a draft', async () => {
    mocks.sources.mockResolvedValue({ total: 1, rows: [{ id: source, number: 'OLD', returnState:'missing' }] })
    const wrapper = await render()
    try {
      expect(wrapper.text()).toContain('缺少出库凭据')
      expect(wrapper.findAll('button').some(b => b.text() === '开退货单')).toBe(false)
      expect(mocks.preview).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('uses the residual tax on a final partial return and limits the refund to it', async () => {
    mocks.preview.mockResolvedValue({code:10000,data:{
      source, sourceVersion, sourceNumber:'QA-SOURCE', customer:'customer',
      items:[{source:'line',goodsName:'Last item',sourceQuantity:3,nums:1,available:1,
        originalNet:0.9999,originalTax:0.13,remainingNet:0.3333,remainingTax:0.0434,tpt:0.3766}]
    }})
    const wrapper = await render()
    try {
      await button(wrapper,'开退货单')
      expect(wrapper.find('.summary').text()).toContain('0.3767')
      await wrapper.find('input[aria-label="计划退款金额"]').setValue('0.3768')
      expect(wrapper.text()).toContain('退款不能超过')
      await button(wrapper,'保存退货草稿')
      expect(mocks.save).not.toHaveBeenCalled()
      await button(wrapper,'只冲减应收')
      await button(wrapper,'保存退货草稿')
      expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({money:0,account:''}))
    } finally { wrapper.unmount() }
  })
  it('审核完成后突出关闭，反审核保持次要操作', async () => {
    const checked = document()
    checked.header.check = 1
    mocks.document.mockResolvedValue(checked)
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const wrapper = await render('?draft=' + identifier)
    try {
      expect(wrapper.get('.controls .el-button--primary').text()).toBe('审核并入账')
      mocks.document.mockResolvedValue({ ...checked, header: { ...checked.header, examine: 1 } })
      await button(wrapper, '审核并入账')
      expect(wrapper.get('.controls .el-button--primary').text()).toBe('关闭')
      expect(wrapper.get('.controls [role="status"]').text()).toContain('已入库并入账')
      expect(wrapper.text()).toContain('反审核退货单')
      expect(mocks.post).toHaveBeenCalledOnce()
    } finally { wrapper.unmount() }
  })
  it('submits the displayed checked version for financial posting without saving or refreshing first', async () => {
    const checked = document(); checked.header.check = 1; mocks.document.mockResolvedValue(checked)
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const wrapper = await render('?draft=' + identifier)
    try { await button(wrapper, '审核并入账'); expect(mocks.post).toHaveBeenCalledWith([identifier], 1, 'd'.repeat(64)); expect(mocks.document).toHaveBeenCalledTimes(2); expect(mocks.save).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
  it('keeps rejected posting visible without rereading and blessing a newer version', async () => {
    const checked = document(); checked.header.check = 1; mocks.document.mockResolvedValue(checked)
    mocks.post.mockRejectedValueOnce(new Error('退款账户余额不足'))
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const wrapper = await render('?draft=' + identifier)
    try { await button(wrapper, '审核并入账'); expect(wrapper.text()).toContain('退款账户余额不足'); expect(mocks.document).toHaveBeenCalledTimes(1); expect(mocks.save).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
  it('refuses options read from a different version and disables saving until an explicit reread', async () => {
    mocks.sourceOptions.mockResolvedValue({ version: 'e'.repeat(64), sourceVersion, items: [] })
    const wrapper = await render('?draft=' + identifier)
    try { expect(wrapper.text()).toContain('退货单或来源已变化'); await button(wrapper, '保存草稿修改'); expect(mocks.save).not.toHaveBeenCalled(); expect(mocks.review).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
  it('allows a reviewer to submit the known detail version when editing options are forbidden', async () => {
    mocks.sourceOptions.mockRejectedValueOnce(new Error('无编辑权限'))
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const wrapper = await render('?draft=' + identifier)
    try { expect(wrapper.text()).toContain('无编辑权限'); await button(wrapper, '保存草稿修改'); expect(mocks.save).not.toHaveBeenCalled(); await button(wrapper, '核对退货单'); expect(mocks.review).toHaveBeenCalledWith([identifier], 1, 'd'.repeat(64)) } finally { wrapper.unmount() }
  })
  it('requires an explicit original serial selection and persists only those selected numbers', async () => {
    mocks.preview.mockResolvedValue({ code: 10000, data: { source, sourceVersion, sourceNumber: 'QA-SOURCE', customer: 'customer', items: [{ source: 'source-line', goodsName: 'QA goods', unit: 'unit', available: 2, nums: 2, price: 100, tpt: 226, serial: '[]', serialRequired: true, availableSerials: ['ORIGINAL-A', 'ORIGINAL-B'], sourceQuantity: 2, serialBaseQuantity: 2 }] } })
    const wrapper = await render()
    try {
      await button(wrapper, '开退货单'); await button(wrapper, '保存退货草稿')
      expect(wrapper.text()).toContain('请按退货基础数量选择可用的原销售序列号'); expect(mocks.save).not.toHaveBeenCalled()
      await wrapper.find('input[aria-label="退货数量 QA goods"]').setValue('2')
      const serialPicker = wrapper.findAllComponents(ElSelect).find(select => select.props('multiple'))!
      expect(serialPicker.exists()).toBe(true)
      serialPicker.vm.$emit('update:modelValue', ['ORIGINAL-A', 'ORIGINAL-B']); await flushPromises()
      await button(wrapper, '保存退货草稿')
      expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({ salesReturnOrderInfos: [expect.objectContaining({ serial: '["ORIGINAL-A","ORIGINAL-B"]' })] }))
    } finally { wrapper.unmount() }
  })
  it('reviews the displayed saved version and rereads only after successful mutation', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const wrapper = await render('?draft=' + identifier)
    try {
      await button(wrapper, '核对退货单')
      expect(mocks.review).toHaveBeenCalledWith([identifier], 1, 'd'.repeat(64))
      expect(mocks.document).toHaveBeenCalledTimes(2)
      expect(mocks.save).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('refuses to review unsaved edits without silently saving them', async () => {
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const wrapper = await render('?draft=' + identifier)
    try {
      await wrapper.find('input[aria-label="退货备注"]').setValue('CHANGED')
      await button(wrapper, '核对退货单')
      expect(wrapper.text()).toContain('请先保存未提交的修改')
      expect(confirm).not.toHaveBeenCalled()
      expect(mocks.review).not.toHaveBeenCalled()
      expect(mocks.save).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('keeps a rejected frozen review visible without automatically blessing a newer version', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    mocks.review.mockRejectedValueOnce(new Error('退货版本已变化'))
    const wrapper = await render('?draft=' + identifier)
    try {
      await button(wrapper, '核对退货单')
      expect(wrapper.text()).toContain('退货版本已变化')
      expect(mocks.document).toHaveBeenCalledTimes(1)
      expect(mocks.save).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('submits selected source IDs and quantities, then actually rereads the persisted draft', async () => {
    const wrapper = await render()
    try {
      await button(wrapper, '开退货单')
      const field = wrapper.get('input[aria-label="退货单编号"]').element as HTMLInputElement
      expect(field.readOnly).toBe(true)
      const number = field.value
      expect(number).toMatch(/^XSTHD\d{17}[0-9A-Z]{7}$/)
      await wrapper.find('input[aria-label="退货数量 QA goods"]').setValue('1')
      await wrapper.find('input[aria-label="退货数量 QA goods"]').trigger('blur')
      expect((wrapper.find('input[aria-label="退货数量 QA goods"]').element as HTMLInputElement).value).toBe('1')
      expect(wrapper.text()).toContain('选中明细预计含税合计：113.0000')
      await button(wrapper, '保存退货草稿')
      expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({ source, sourceVersion, number, salesReturnOrderInfos: [{ id: undefined, source: 'source-line', nums: 1, serial: '[]', data: '' }] }))
      expect(mocks.document).toHaveBeenCalledWith(identifier)
      expect(wrapper.vm.$route.query).toEqual({ draft: identifier })
      expect(mocks.document).toHaveBeenCalledTimes(1)
      expect(mocks.list).toHaveBeenCalledTimes(1)
      expect(mocks.sources).toHaveBeenCalledTimes(1)
      expect(wrapper.text()).toContain('已保存')
      expect(wrapper.findAll('button').some(item => item.text() === '保存草稿修改')).toBe(true)
    } finally { wrapper.unmount() }
  })
  it('keeps a failed save visible and does not invent a saved ID or reread a new version', async () => {
    mocks.save.mockRejectedValue(new Error('可退数量已经被其他草稿占用'))
    const wrapper = await render()
    try { await button(wrapper, '开退货单'); await button(wrapper, '保存退货草稿'); expect(wrapper.text()).toContain('可退数量已经被其他草稿占用'); expect(mocks.document).not.toHaveBeenCalled(); expect(wrapper.findAll('button').some(item => item.text() === '保存退货草稿')).toBe(true) } finally { wrapper.unmount() }
  })
  it('does not create again when saving succeeded but the persisted detail cannot be read', async () => {
    mocks.document.mockRejectedValue(new Error('详情读取暂不可用'))
    const wrapper = await render()
    try { await button(wrapper, '开退货单'); await button(wrapper, '保存退货草稿'); expect(wrapper.text()).toContain('草稿已保存，详情读取失败'); const save = wrapper.findAll('button').find(item => item.text() === '保存草稿修改')!; expect(save.attributes('disabled')).toBeDefined(); await save.trigger('click'); expect(mocks.save).toHaveBeenCalledTimes(1); expect(wrapper.text()).toContain('重新读取草稿') } finally { wrapper.unmount() }
  })
  it('rejects a stale version transferred from the source preview instead of blessing it', async () => {
    const wrapper = await render('?source=' + source + '&sourceVersion=' + 'e'.repeat(64))
    try { expect(wrapper.text()).toContain('来源销售单已变化'); expect(wrapper.findAll('button').some(item => item.text() === '保存退货草稿')).toBe(false); expect(mocks.save).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
  it('refuses zero selected quantities locally without silently dropping the selected line', async () => {
    const wrapper = await render()
    try { await button(wrapper, '开退货单'); await wrapper.find('input[aria-label="退货数量 QA goods"]').setValue('0'); await button(wrapper, '保存退货草稿'); expect(wrapper.text()).toContain('数量大于零'); expect(mocks.save).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
  it('reopens an actual saved draft URL without preparing another new source draft', async () => {
    const wrapper = await render('?draft=' + identifier)
    try { expect(mocks.document).toHaveBeenCalledWith(identifier); expect(mocks.preview).not.toHaveBeenCalled(); expect(mocks.sourceDocument).not.toHaveBeenCalled(); expect(wrapper.text()).toContain('已保存'); expect(mocks.save).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
  it('does not let the initial account preload overwrite a later keyword search', async () => {
    let finish!:(rows:any[])=>void
    mocks.accounts.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve})).mockResolvedValue([{id:'chosen-account',name:'Filtered refund account',number:'UNIQUE'}])
    const wrapper=await render()
    try {await button(wrapper,'开退货单');const search=wrapper.findComponent(ElSelect).props('remoteMethod') as (value:string)=>void;search('UNIQUE');await flushPromises();finish([{id:'old-account',name:'Old unfiltered account'}]);await flushPromises();expect(mocks.accounts).toHaveBeenLastCalledWith(source,'UNIQUE',false);expect(wrapper.findComponent(ElSelect).findAllComponents({name:'ElOption'}).map(option=>option.props('value'))).toEqual(['chosen-account'])}finally{wrapper.unmount()}
  })
})
