import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ElementPlus, { ElMessageBox } from 'element-plus'
import { flushPromises, mount } from '@vue/test-utils'
import InvoiceDialog from './InvoiceDialog.vue'

const add = vi.hoisted(() => vi.fn())
vi.mock('@/apis/finance/otherDocuments', () => ({ TradeInvoiceAPI: { add } }))

const record = { id: 'one', typeCode: 'sell', orderNo: 'A', invoiceAmount: 30, contactUnit: '测试客户' }
const render = () => mount(InvoiceDialog, {
  props: { visible: false, selectedRecords: [record, { ...record, id: 'two', orderNo: 'B', invoiceAmount: 20 }] },
  attachTo: document.body, global: { plugins: [ElementPlus] }
})
let view: ReturnType<typeof render>
beforeEach(async () => {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  add.mockReset().mockResolvedValue({ code: 10000, data: 'FP20260101-000012' })
  view = render()
  await view.setProps({ visible: true })
  await flushPromises()
})
afterEach(() => {
  view.unmount()
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
})

describe('购销发票自动编号', () => {
  it('displays the issuance rule without reserving or accepting a number', async () => {
    const field = document.querySelector('.auto-number')!
    expect(field.textContent).toContain('自动生成')
    expect(field.querySelector('input')).toBeNull()
    await view.get('.invoice-editor .detail-heading button').trigger('click')
    await flushPromises()
    expect(view.emitted('update:visible')).toEqual([[false]])
    expect(add).not.toHaveBeenCalled()
  })

  it('keeps edited fields when the user cancels leaving', async () => {
    const confirm = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('cancel')
    try {
      const remark = view.get('textarea')
      await remark.setValue('未登记备注')
      await view.get('.detail-heading button').trigger('click')
      await flushPromises()
      expect(confirm).toHaveBeenCalledTimes(1)
      expect(view.emitted('update:visible')).toBeUndefined()
      expect(remark.element.value).toBe('未登记备注')
      expect(add).not.toHaveBeenCalled()
    } finally { confirm.mockRestore() }
  })

  it('submits both amounts once and displays only the number returned by the service', async () => {
    const submit = document.querySelector<HTMLButtonElement>('.invoice-editor .detail-actions button.el-button--primary')!
    submit.click()
    submit.click()
    await flushPromises()
    expect(add).toHaveBeenCalledTimes(1)
    const payload = add.mock.calls[0][0]
    expect(payload).not.toHaveProperty('number')
    expect(payload.infos).toEqual([
      { type: 'sell', id: 'one', amount: 30 }, { type: 'sell', id: 'two', amount: 20 }
    ])
    expect(view.emitted('invoice-success')).toEqual([['FP20260101-000012']])
  })
})
