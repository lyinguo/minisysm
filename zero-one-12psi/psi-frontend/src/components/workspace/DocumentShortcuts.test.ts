import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { ElIcon } from 'element-plus'
import DocumentShortcuts from './DocumentShortcuts.vue'

const push = vi.hoisted(() => vi.fn())
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))

function render(paths: string[]) {
  return mount(DocumentShortcuts, {
    props: { entries: paths.map(path => ({ path, group: '', label: path })) },
    global: { components: { ElIcon }, stubs: { GettingStarted: true } }
  })
}

describe('工作台业务入口', () => {
  beforeEach(() => { push.mockClear() })

  it('按地址合并查单与收发货，保留每个有权限的开单、退货和结算去向', async () => {
    const paths = [
      '/purchase-booking', '/purchase-booking-report', '/purchase-order', '/purchase-order-report',
      '/purchase-return', '/purchase-return-report',
      '/sales-booking', '/sales-booking-report', '/sales-order', '/sales-order-report',
      '/sales-return', '/sales-return-report',
      '/inventory-query', '/transfer-order-report', '/receipt-order', '/payment-order',
      '/receipt-order-report', '/payment-order-report'
    ]
    const page = render([...paths, '/purchase-booking-report', '/sales-order-report'])
    try {
      const daily = page.findAll('.daily button')
      expect(daily.map(button => button.text())).toEqual([
        '我要进货', '我要卖货', '查询库存', '登记收款', '登记付款', '更多业务'
      ])
      for (const button of daily.slice(2)) await button.trigger('click')
      for (const tab of page.findAll('#business-catalog header button')) {
        await tab.trigger('click')
        const registers = page.get('.shortcuts')
        if (tab.text() === '采购') expect(registers.text()).toContain('采购订单 · 按订单收货')
        if (tab.text() === '销售') expect(registers.text()).toContain('销售订单 · 按订单发货')
        for (const link of page.findAll('#business-catalog .start-actions button, .shortcuts button')) {
          await link.trigger('click')
        }
      }
      expect(push.mock.calls.map(([path]) => path).sort()).toEqual([...paths].sort())
    } finally { page.unmount() }
  })

  it('仅有查询库存权限时保留入口，不显示空的更多业务', async () => {
    const page = render(['/inventory-query'])
    try {
      expect(page.findAll('button')).toHaveLength(1)
      await page.get('button').trigger('click')
      expect(push).toHaveBeenCalledWith('/inventory-query')
    } finally { page.unmount() }
  })

  it('只有原单处理权限时能按单收货，不能新开采购单', async () => {
    const page = render(['/purchase-booking-report'])
    try {
      await page.get('.daily button').trigger('click')
      expect(page.findAll('.scenarios .start-actions button')).toHaveLength(1)
      await page.get('.scenarios .start-actions button').trigger('click')
      expect(push).toHaveBeenCalledWith('/purchase-booking-report')
      await page.get('.daily button[aria-controls]').trigger('click')
      expect(page.find('.scenarios').exists()).toBe(false)
      expect(page.find('#business-catalog .start-actions').exists()).toBe(false)
      expect(page.findAll('.shortcuts button')).toHaveLength(1)
    } finally { page.unmount() }
  })
})
