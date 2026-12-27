import { describe, expect, it } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import Preview from './PurchaseReturnSourceDialog.vue'

describe('purchase return source facts', () => {
  it('distinguishes source allowance, draft reservations and current warehouse stock without reporting a save', async () => {
    const wrapper = mount(Preview, { props: { modelValue: true, loading: false, error: '', source: { source: 'receipt', sourceNumber: 'QA-RECEIPT', sourceVersion: 'a'.repeat(64), supplier: 'supplier', supplierName: '原供货商', frame: 'org', user: 'actor', total: 150, actual: 169.5, items: [{ source: 'line', goodsName: '实际采购商品', unit: '箱', sourceQuantity: 2, returned: 0, reserved: .5, available: 1.5, stockQuantity: .8, price: 100, tpt: 169.5, serialRequired: true, availableSerials: ['ORIGINAL-SERIAL'] }] } }, global: { plugins: [ElementPlus] } })
    try {
      await flushPromises()
      const panel = wrapper.get('.purchase-return-preview')
      expect(panel.get('h2').text()).toBe('采购退货来源预览')
      const text = panel.text()
      expect(text).toContain('尚未生成退货单')
      expect(text).toContain('草稿占用')
      expect(text).toContain('当前库存')
      expect(text).toContain('0.8')
      expect(text).toContain('原供货商')
      expect(text).toContain('ORIGINAL-SERIAL')
      expect(text).toContain('169.5000')
      expect(text).not.toContain('保存成功')
      await panel.findAll('button').find(button => button.text() === '继续填写退货单')!.trigger('click')
      expect(wrapper.emitted('continue')).toEqual([['receipt', 'a'.repeat(64)]])
      await panel.get('.detail-heading button').trigger('click')
      await flushPromises()
      expect(wrapper.emitted('update:modelValue')).toEqual([[false]])
      await wrapper.setProps({ modelValue: false })
      expect(wrapper.find('.purchase-return-preview').exists()).toBe(false)
    } finally { wrapper.unmount() }
  })
})
