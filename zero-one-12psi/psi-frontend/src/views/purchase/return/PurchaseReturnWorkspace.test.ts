import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ElementPlus, { ElMessageBox } from 'element-plus'
const api = vi.hoisted(() => ({ getList: vi.fn(), getDocument: vi.fn(), preview: vi.fn(), list: vi.fn(), document: vi.fn(), sourceOptions: vi.fn(), accounts: vi.fn(), save: vi.fn(), review: vi.fn(), post: vi.fn() }))
vi.mock('@/apis/purchase/purchaseOrder', () => ({ PurchaseNoteAPI: api }))
vi.mock('@/apis/purchase/returnSource', () => ({ purchaseReturnSourceApi: api }))
vi.mock('@/apis/purchase/returnDraft', () => ({ returnDraftApi: api }))
import Workspace from './PurchaseReturnWorkspace.vue'
const id = 'a'.repeat(32), version = 'b'.repeat(64), sourceVersion = 'c'.repeat(64)
const item = { id: 'line', source: 'original', goodsName: '商品', nums: 1, available: 2, price: 100, tpt: 113, serial: '[]' }
async function render(query = '') {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/purchase-return', component: { template: '<div />' } }] })
  await router.push('/purchase-return' + query)
  const wrapper = mount(Workspace, { global: { plugins: [router, ElementPlus] } })
  await flushPromises(); return { wrapper, router }
}
async function click(wrapper: Awaited<ReturnType<typeof render>>['wrapper'], text: string) { await wrapper.findAll('button').find(b => b.text() === text)!.trigger('click'); await flushPromises() }
describe('persisted purchase return workspace', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.restoreAllMocks()
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    api.getList.mockResolvedValue({ code: 10000, data: { rows: [{ id: 'source', number: '原采购单' }], total: 1 } })
    api.getDocument.mockResolvedValue({ code: 10000, data: { version: sourceVersion, header: { supplierName: '供应商' } } })
    api.preview.mockResolvedValue({ source: 'source', sourceVersion, sourceNumber: '原采购单', supplier: 'supplier', items: [item] })
    api.list.mockResolvedValue({ rows: [], total: 0 })
    api.document.mockResolvedValue({ version, sourceVersion, header: { id, source: 'source', number: '采购退货', supplierName: '供应商', timeText: '2026-11-16 00:00:00', money: 0, cost: 0, examine: 0, check: 0, nucleus: 0 }, items: [item] })
    api.sourceOptions.mockResolvedValue({ version, sourceVersion, items: [item] })
    api.accounts.mockResolvedValue([]); api.save.mockResolvedValue(id)
  })
  it('在工作区内开单，返回时保护输入并保留原采购单筛选', async () => {
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('cancel')
      .mockResolvedValueOnce('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const { wrapper, router } = await render()
    try {
      const filter = 'input[aria-label="来源采购单编号"]'
      await wrapper.get(filter).setValue('原采购单')
      await click(wrapper, '选择此来源')
      expect(wrapper.get('.purchase-return-panel h2').text()).toBe('新建采购退货草稿')
      expect(wrapper.get('.el-tabs').attributes('style')).toContain('display: none')
      const note = 'textarea[aria-label="退货备注"]'
      await wrapper.get(note).setValue('保留备注')
      await click(wrapper, '返回采购单列表')
      expect(wrapper.get<HTMLTextAreaElement>(note).element.value).toBe('保留备注')
      await click(wrapper, '关闭')
      expect(confirm).toHaveBeenCalledTimes(2)
      expect(wrapper.find('.purchase-return-panel').exists()).toBe(false)
      expect(wrapper.get<HTMLInputElement>(filter).element.value).toBe('原采购单')
      expect(router.currentRoute.value.fullPath).toBe('/purchase-return')
      expect(api.save).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('从定位链接关闭已保存退单时只移除单据参数，再次定位能打开新来源', async () => {
    const { wrapper, router } = await render('?filter=kept&draft=' + id)
    try {
      expect(wrapper.get('.purchase-return-panel h2').text()).toBe('采购退货单详情')
      await click(wrapper, '返回退货单列表')
      expect(router.currentRoute.value.query).toEqual({ filter: 'kept' })
      expect(wrapper.find('.purchase-return-panel').exists()).toBe(false)
      await router.push('/purchase-return?source=source&sourceVersion=' + sourceVersion)
      await flushPromises()
      expect(wrapper.get('.purchase-return-panel h2').text()).toBe('新建采购退货草稿')
      expect(api.preview).toHaveBeenCalledWith('source')
    } finally { wrapper.unmount() }
  })
  it('saves original line identity then reopens actual persisted UUID and binds refresh URL', async () => {
    const { wrapper, router } = await render()
    try {
      await click(wrapper, '选择此来源'); await click(wrapper, '保存退货草稿')
      expect(api.save).toHaveBeenCalledWith(expect.objectContaining({ source: 'source', sourceVersion, details: [expect.objectContaining({ source: 'original', nums: 2 })] }))
      const savedTime = new Date(api.save.mock.calls[0][0].time.replace(' ', 'T') + '+08:00').getTime()
      expect(Math.abs(savedTime - Date.now())).toBeLessThan(5000)
      expect(api.document).toHaveBeenCalledWith(id); expect(router.currentRoute.value.query.draft).toBe(id)
      expect(wrapper.text()).toContain('供应商')
    } finally { wrapper.unmount() }
  })
  it('reopens a saved draft without creating another and edits the exact displayed versions', async () => {
    const { wrapper } = await render('?draft=' + id)
    try { expect(api.preview).not.toHaveBeenCalled(); await click(wrapper, '保存草稿修改'); expect(api.save).toHaveBeenCalledWith(expect.objectContaining({ id, version, sourceVersion, number: '采购退货', details: [expect.objectContaining({ id: 'line', source: 'original', nums: 1 })] })) } finally { wrapper.unmount() }
  })
  it('keeps rejected input visible without fetching a new version for retry', async () => {
    api.save.mockRejectedValueOnce(new Error('来源数量已被占用'))
    const { wrapper } = await render('?draft=' + id)
    try {
      const number = wrapper.get('input[aria-label="退货单编号"]').element as HTMLInputElement
      expect(number.readOnly).toBe(true)
      expect(number.value).toBe('采购退货')
      await wrapper.find('textarea[aria-label="退货备注"]').setValue('保留输入'); await click(wrapper, '保存草稿修改'); expect(wrapper.text()).toContain('来源数量已被占用'); expect(wrapper.find('textarea[aria-label="退货备注"]').element).toHaveProperty('value', '保留输入'); expect(api.document).toHaveBeenCalledTimes(1) } finally { wrapper.unmount() }
  })
  it('rejects stale source options before allowing edits to save', async () => {
    api.sourceOptions.mockResolvedValueOnce({ version: 'd'.repeat(64), sourceVersion, items: [item] })
    const { wrapper } = await render('?draft=' + id)
    try { expect(wrapper.text()).toContain('退货单或来源已变化'); await click(wrapper, '保存草稿修改'); expect(api.save).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
  it('每步只突出一个下一步，完成后不引导撤销', async () => {
    const draft = await api.document()
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const { wrapper } = await render('?draft=' + id)
    try {
      const actions = () => wrapper.findAll('.return-actions .el-button--primary').map(item => item.text())
      expect(actions()).toEqual(['核对退货单'])
      await wrapper.get('textarea[aria-label="退货备注"]').setValue('原单修改')
      expect(actions()).toEqual(['保存草稿修改'])
      await click(wrapper, '保存草稿修改')
      expect(actions()).toEqual(['核对退货单'])
      api.document.mockResolvedValue({ ...draft, header: { ...draft.header, check: 1 } })
      await click(wrapper, '核对退货单')
      expect(actions()).toEqual(['审核并入账'])
      expect(api.post).not.toHaveBeenCalled()
      api.document.mockResolvedValue({ ...draft, header: { ...draft.header, check: 1, examine: 1 } })
      await click(wrapper, '审核并入账')
      expect(actions()).toEqual(['关闭'])
      expect(wrapper.get('.return-actions [role="status"]').text()).toContain('已出库并入账')
    } finally { wrapper.unmount() }
  })
  it('核对成功但读取失败时保留重新读取入口，不能用旧版本重复核对', async () => {
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const { wrapper } = await render('?draft=' + id)
    try {
      api.document.mockRejectedValueOnce(new Error('读取超时'))
      await click(wrapper, '核对退货单')
      expect(wrapper.get('.return-actions [role="status"]').text()).toContain('重新读取')
      await click(wrapper, '核对退货单')
      expect(api.review).toHaveBeenCalledOnce()
      expect(api.post).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('checks the displayed version without saving or silently refreshing before mutation', async () => {
    api.review.mockResolvedValueOnce(1)
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const { wrapper } = await render('?draft=' + id)
    try { await click(wrapper, '核对退货单'); expect(api.review).toHaveBeenCalledWith([id], 1, version); expect(api.save).not.toHaveBeenCalled(); expect(api.document).toHaveBeenCalledTimes(2) } finally { wrapper.unmount() }
  })
  it('refuses unsaved edits instead of checking different content', async () => {
    const confirm = vi.spyOn(ElMessageBox, 'confirm')
    const { wrapper } = await render('?draft=' + id)
    try { await wrapper.find('textarea[aria-label="退货备注"]').setValue('新内容'); await click(wrapper, '核对退货单'); expect(wrapper.text()).toContain('请先保存未提交的修改'); expect(api.review).not.toHaveBeenCalled(); expect(confirm).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
  it('posts the displayed checked version and rereads only after successful mutation', async () => {
    const doc = await api.document(); doc.header.check = 1; api.document.mockResolvedValue(doc)
    api.post.mockResolvedValueOnce(1)
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const { wrapper } = await render('?draft=' + id)
    try { await click(wrapper, '审核并入账'); expect(api.post).toHaveBeenCalledWith([id], 1, version); expect(api.save).not.toHaveBeenCalled(); expect(api.document).toHaveBeenCalledTimes(3) } finally { wrapper.unmount() }
  })
  it('keeps an approved return without posting evidence visible and read only', async () => {
    const doc = await api.document()
    const reason = '已审核，但缺少当时的入账记录，无法安全撤销。'
    Object.assign(doc.header, { examine: 1, check: 1, postingBlock: reason })
    doc.items = [{ ...item, serial: 'LEGACY-SN' }]
    api.document.mockResolvedValue(doc)
    api.list.mockResolvedValue({ rows: [{ ...doc.header, version }], total: 1 })
    const { wrapper } = await render('?draft=' + id)
    try {
      expect(wrapper.text()).toContain(reason)
      expect(wrapper.text()).toContain('LEGACY-SN')
      expect(wrapper.text()).not.toContain('选择退回的原采购序列号')
      expect(wrapper.text()).toContain('仅供查阅')
      expect(wrapper.text()).toContain('查看原因')
      expect(wrapper.text()).not.toContain('反审核退货单')
      expect(wrapper.text()).not.toContain('保存草稿修改')
      expect(wrapper.text()).not.toContain('反审核选中')
      expect(api.sourceOptions).not.toHaveBeenCalled()
      expect(api.post).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('blocks settled unapproved records and unposted source purchases', async () => {
    const doc = await api.document()
    Object.assign(doc.header, { examine: 0, check: 1, nucleus: 2 })
    api.document.mockResolvedValue(doc)
    api.getList.mockResolvedValue({ code: 10000, data: { rows: [{ id: 'old', postingConfirmed: false }], total: 1 } })
    const { wrapper } = await render('?draft=' + id)
    try {
      expect(wrapper.text()).toContain('已有核销状态')
      expect(wrapper.text()).toContain('缺少入账记录')
      expect(wrapper.text()).not.toContain('选择此来源')
      expect(wrapper.text()).not.toContain('反核对退货单')
      expect(wrapper.text()).not.toContain('审核并入账')
      expect(api.preview).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('allows reversal for a verified posted return with a completed refund', async () => {
    const doc = await api.document()
    Object.assign(doc.header, { examine: 1, check: 1, nucleus: 2 })
    api.document.mockResolvedValue(doc)
    api.post.mockResolvedValueOnce(1)
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const { wrapper } = await render('?draft=' + id)
    try {
      await click(wrapper, '反审核退货单')
      expect(api.post).toHaveBeenCalledWith([id], 0, version)
    } finally { wrapper.unmount() }
  })
  it('keeps rejected posting visible without silently fetching a newer version', async () => {
    const doc = await api.document(); doc.header.check = 1; api.document.mockResolvedValue(doc)
    api.post.mockRejectedValueOnce(new Error('原仓库库存不足'))
    vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
    const { wrapper } = await render('?draft=' + id)
    try { await click(wrapper, '审核并入账'); expect(wrapper.text()).toContain('原仓库库存不足'); expect(api.post).toHaveBeenCalledWith([id], 1, version); expect(api.document).toHaveBeenCalledTimes(2); expect(api.save).not.toHaveBeenCalled() } finally { wrapper.unmount() }
  })
})
