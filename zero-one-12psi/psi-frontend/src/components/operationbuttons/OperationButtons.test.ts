import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import ElementPlus, { ElMessage } from 'element-plus'
import { PurchaseNoteAPI } from '@/apis/purchase/purchaseOrder'
import OperationButtons from './OperationButtons.vue'

const { getFile } = vi.hoisted(() => ({ getFile: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => ({ getFile }), DataUpType: {} }))
vi.mock('./AddDialog.vue', () => ({ default: { template: '<div />' } }))

enableAutoUnmount(afterEach)
const downloads: string[] = []
const createURL = vi.fn(() => 'blob:excel')
const revokeURL = vi.fn()

beforeEach(() => {
  downloads.length = 0
  vi.stubGlobal('URL', class extends URL {
    static createObjectURL = createURL
    static revokeObjectURL = revokeURL
  })
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    downloads.push(this.download)
  })
})
afterEach(() => {
  ElMessage.closeAll()
  vi.restoreAllMocks()
  vi.clearAllMocks()
  vi.unstubAllGlobals()
})

function render(props: InstanceType<typeof OperationButtons>['$props']) {
  const wrapper = mount(OperationButtons, {
    props: { showAdd: false, showRefresh: false, ...props },
    global: {
      plugins: [ElementPlus],
      stubs: {
        ElDialog: { props: ['modelValue'], template: '<section v-if="modelValue"><slot /></section>' }
      }
    }
  })
  const button = (label: string) => wrapper.findAll('button').find(b => b.text() === label)!
  async function upload(file: File) {
    const input = wrapper.get('input[type=file]')
    Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
    await input.trigger('change')
    await flushPromises()
  }
  return { wrapper, button, upload }
}

describe('单据列表导入和导出', () => {
  it('未提供导入或导出能力时隐藏入口', () => {
    const { wrapper } = render({})
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('采购单的简单报表请求包含全部已选单据，支持直接返回 Blob', async () => {
    const blob = new Blob(['workbook'])
    getFile.mockResolvedValueOnce(blob)
    const { wrapper, button } = render({
      importApi: vi.fn(),
      exportSimpleReportApi: PurchaseNoteAPI.exportSimpleReport.bind(PurchaseNoteAPI),
      selectedOrderIds: [' PO-01 ', 'PO-02', 3],
      exportFileName: '采购单'
    })
    await button('导入 / 导出').trigger('click')
    await wrapper.findAll('[role=tab]').find(tab => tab.text() === '导出数据')!.trigger('click')
    expect(wrapper.text()).not.toContain('导出详细报表')
    await button('导出简单报表').trigger('click')
    await flushPromises()
    expect(getFile).toHaveBeenCalledWith('/j3-purchase/purchase-note/export/simple',
      { ids: 'PO-01,PO-02,3' }, expect.objectContaining({ responseType: 'blob' }))
    expect(createURL).toHaveBeenCalledWith(blob)
    expect(revokeURL).toHaveBeenCalledWith('blob:excel')
    expect(downloads).toEqual(['采购单.xlsx'])
    expect(wrapper.emitted('export')).toHaveLength(1)
  })

  it('详细报表保留 ID 数组，并读取 data 内的 Blob 和服务器文件名', async () => {
    const blob = new Blob(['detail'])
    const exportDetailReportApi = vi.fn().mockResolvedValue({
      data: blob,
      headers: { 'content-disposition': "attachment; filename*=UTF-8''" + encodeURIComponent('购货明细.xlsx') }
    })
    const { wrapper, button } = render({ exportDetailReportApi, selectedOrderIds: [1, 'PO-02'] })
    await button('导出数据').trigger('click')
    expect(wrapper.text()).not.toContain('导出简单报表')
    expect(wrapper.find('input[type=file]').exists()).toBe(false)
    await button('导出详细报表').trigger('click')
    await flushPromises()
    expect(exportDetailReportApi).toHaveBeenCalledWith([1, 'PO-02'])
    expect(createURL).toHaveBeenCalledWith(blob)
    expect(downloads).toEqual(['购货明细.xlsx'])
    expect(wrapper.emitted('export-detail')).toHaveLength(1)
  })

  it('未勾选、无效和超过后端数量限制的选择禁止导出', async () => {
    const exportSimpleReportApi = vi.fn()
    const { wrapper, button } = render({ exportSimpleReportApi })
    await button('导出数据').trigger('click')
    expect(wrapper.text()).toContain('先在列表勾选')
    const ids = Array.from({ length: 201 }, (_, i) => i + 1)
    for (const selectedOrderIds of [[], [0], ['  '], ['a,b'], ['a', ' a '], ids]) {
      await wrapper.setProps({ selectedOrderIds })
      expect(button('导出简单报表').attributes('disabled')).toBeDefined()
    }
    expect(wrapper.text()).toContain('最多导出 200')
    await wrapper.setProps({ selectedOrderIds: ids.slice(0, 200) })
    expect(button('导出简单报表').attributes('disabled')).toBeUndefined()
    expect(exportSimpleReportApi).not.toHaveBeenCalled()
  })

  it('错误响应和空文件不会被当作成功导出的工作表', async () => {
    const exportSimpleReportApi = vi.fn()
      .mockResolvedValueOnce(new Blob(['{}'], { type: 'application/json' }))
      .mockResolvedValueOnce({ data: new Blob() })
    const { wrapper, button } = render({ exportSimpleReportApi, selectedOrderIds: [1] })
    await button('导出数据').trigger('click')
    for (let i = 0; i < 2; i++) {
      await button('导出简单报表').trigger('click')
      await flushPromises()
    }
    expect(exportSimpleReportApi).toHaveBeenCalledTimes(2)
    expect(downloads).toEqual([])
    expect(wrapper.emitted('export')).toBeUndefined()
  })

  it('销售订单仅导入，可下载模板，校验失败后允许修正重试', async () => {
    const importApi = vi.fn().mockRejectedValueOnce(new Error('第 3 行缺少商品')).mockResolvedValueOnce(true)
    const importTemplateApi = vi.fn().mockResolvedValue({ data: new Blob(['template']) })
    const { wrapper, button, upload } = render({ importApi, importTemplateApi, templateFileName: '销售订单模板.xlsx' })
    await button('导入订单').trigger('click')
    expect(wrapper.text()).not.toContain('导出数据')
    await button('下载模板').trigger('click')
    await flushPromises()
    expect(downloads).toEqual(['销售订单模板.xlsx'])
    await upload(new File([], '无内容.xlsx'))
    expect(importApi).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('请选择非空')
    await upload(new File(['bad'], 'orders.xlsx'))
    expect(wrapper.text()).toContain('第 3 行缺少商品')
    const fixed = new File(['ok'], 'orders.xlsx')
    await upload(fixed)
    expect(importApi).toHaveBeenCalledTimes(2)
    expect(importApi).toHaveBeenLastCalledWith(fixed)
    expect(wrapper.emitted('import-data')?.[1]).toEqual([{ success: true, result: true, file: fixed }])
    expect(wrapper.find('.batch-content').exists()).toBe(false)
  })
})
