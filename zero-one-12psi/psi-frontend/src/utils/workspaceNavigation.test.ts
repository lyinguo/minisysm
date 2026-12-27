import { describe, expect, it } from 'vitest'
import { dailyMenus, canOpenSettings, navigationEntries, sidebarGroups, usageGuide } from './workspaceNavigation'
import routes from '@/router/main'
import { relatedAction } from './workflowGuide'
import { documentTask, matchingEntries, pageLabel, tradePurpose } from './documentTasks'
import { actionsFor, deskLinks } from './workspaceActions'
import type { Menu } from '@/apis/login/type'

describe('workspace navigation', () => {
  it('keeps a single permitted workspace, without inventing an action or a source', () => {
    const allowed = new Set(['/purchase-booking', '/purchase-order-report', '/sales-order'])
    expect(deskLinks('/purchase-booking', allowed).map(item => item.path))
      .toEqual(['/purchase-booking', '/purchase-order-report'])
    expect(deskLinks('/purchase-order', allowed)).toEqual([])
    expect(deskLinks('/sales-order', allowed)).toEqual([])
    expect(deskLinks('/unknown', allowed)).toEqual([])
  })
  it('offers only permitted actions and distinguishes an existing order from a direct purchase', () => {
    const routes = new Set(['/purchase-order', '/purchase-booking-report'])
    const choices = actionsFor(routes)
    expect(choices.map(item => item.title)).toEqual(['按订单收货', '直接进货'])
    const entries = choices.map(item => ({ path: item.path, group: item.area, label: item.title }))
    expect(matchingEntries(entries, '货到了').map(item => item.path)).toEqual(['/purchase-booking-report'])
    expect(actionsFor(new Set())).toEqual([])
  })
  it('distinguishes planned orders from actual stock movements without changing routes', () => {
    const paths = ['/purchase-booking', '/purchase-order', '/sales-booking', '/sales-order']
    expect(paths.map(tradePurpose)).toEqual(['订货', '入库', '接单', '出库'])
    expect(tradePurpose('/purchase-order-report')).toBe('')
    expect(tradePurpose()).toBe('')
    expect(tradePurpose('/custom')).toBe('')
  })
  it('提取常用资料、隐藏模拟结算并保留原始菜单授权', () => {
    const account = { id: 'user', icon: '', text: '用户管理', href: '/user-manage' }
    const master = { id: 'base', icon: '', text: '基础资料', children: [{ ...account, href: '/customer-manage' }] }
    const menus = [{ id: 'params', text: '系统参数', icon: '', children: [master, account] },
      { id: 'demo', text: '费用预览', icon: '', href: '/purchase-sales-cost' }]
    expect(dailyMenus(menus).map(group => group.text)).toEqual(['基础资料', '系统管理'])
    expect(menus[0].children).toHaveLength(2)
    expect(navigationEntries(menus, () => true).map(i => i.path)).toEqual(['/customer-manage','/user-manage'])
    expect(canOpenSettings('/user-manage', menus, false)).toBe(true)
    expect(canOpenSettings('/USER-ROLE/', menus, false)).toBe(false)
    expect(canOpenSettings('/sysmanage/menu', menus, false)).toBe(false)
    expect(canOpenSettings('/sysmanage/menu', [], true)).toBe(true)
    expect(canOpenSettings('/purchase-sales-cost', menus, false)).toBe(false)
    expect(canOpenSettings('/sales-order', [], false)).toBe(true)
  })
  it('merges duplicate sibling headings without changing the grants or merging named destinations', () => {
    const a = { id: 'a', text: '销售明细', icon: '', href: '/detail' }
    const b = { id: 'b', text: '销售排行', icon: '', href: '/ranking' }
    const group = { id: '1', text: '销售报表', icon: '', children: [a] }
    const link = { ...group, id: '3', href: '/other' }
    const result = sidebarGroups([group, { ...group, id: '2', children: [b] }, link])
    expect(result).toEqual([{ ...group, children: [a, b] }, link])
    expect(group.children).toEqual([a])
  })
  it('searches only configured menu entries with existing local routes, including reports', () => {
    const menus: Menu[] = [{ id: 'root', text: '采购管理', icon: '', children: [
      { id: 'purchase', text: '采购单', icon: '', href: '/purchase-order', hasReport: true },
      { id: 'duplicate', text: '重复入口', icon: '', href: '/purchase-order' },
      { id: 'missing', text: '无效入口', icon: '', href: '/missing' },
      { id: 'external', text: '外部入口', icon: '', href: '//external.example' }
    ] }]
    const paths = new Set(['/purchase-order', '/purchase-order-report'])
    expect(navigationEntries(menus, path => paths.has(path))).toEqual([
      { path: '/purchase-order', label: '采购单', group: '采购管理' },
      { path: '/purchase-order-report', label: '采购单 · 查单', group: '采购管理' }
    ])
    expect(navigationEntries([], () => true)).toEqual([])
  })
  it('uses explicit report destinations rather than inventing another suffix', () => {
    expect(navigationEntries([{ id: 'one', text: '采购', icon: '', href: '/purchase', hasReport: true, reportHref: '/report/purchase/summary' }], () => true).map(entry => entry.path))
      .toEqual(['/purchase', '/report/purchase/summary'])
  })
  it('finds a permitted register by task, its previous label, or a combination of words', () => {
    const list = navigationEntries([{ id: '1', icon: '', href: '/purchase-booking', text: '采购订单', hasReport: true }], () => true)
    for (const query of ['查单', '收货', '采购 审核', '采购订单报表']) {
      expect(matchingEntries(list, query).map(e => e.path)).toEqual(['/purchase-booking-report'])
    }
    expect(matchingEntries(list, '销售')).toEqual([])
    expect(matchingEntries(list, '')).toEqual(list)
    expect(documentTask('/report/purchase/summary')).toBeUndefined()
    expect(pageLabel('/report/purchase/detail', '采购明细')).toBe('采购明细')
    expect(pageLabel('/sales-order-report', '销售单报表')).toBe('销售单 · 查单')
  })
  it('does not create a document shortcut when an explicit report or no grant is configured', () => {
    const item = { id: '1', icon: '', href: '/sales-order', text: '销售单', hasReport: true, reportHref: '/report/sales/detail' }
    const results = navigationEntries([item], () => true)
    expect(results.map(e => e.path)).toEqual(['/sales-order', '/report/sales/detail'])
    expect(matchingEntries(results, '出库').map(e => e.path)).toEqual(['/sales-order'])
    expect(matchingEntries(results, '审核出库')).toEqual([])
    expect(matchingEntries(navigationEntries([{ ...item, hasReport:false }], () => true), '查单')).toEqual([])
  })
  it('guides every live business route without treating a document as a statistics page', () => {
    const pages = routes.flatMap(r => r.children || []).filter(r => r.component && !r.redirect)
    expect(pages.length).toBeGreaterThanOrEqual(85)
    for (const route of pages) {
      const path = '/' + route.path
      const guide = usageGuide(path)
      expect(guide.steps.length, path).toBeGreaterThanOrEqual(2)
      expect(guide.summary, path).not.toMatch(/按日期和业务对象筛选记录|录入业务对象和单据明细|查询已有资料，或新增|按仓库和商品查看库存，或维护/)
      if (documentTask(path)) expect(guide.group, path).not.toBe('报表查询')
    }
    expect(usageGuide('/sales-order-report').summary).toContain('审核才会扣库存')
    expect(usageGuide('/purchase-order-report').steps.join('')).toContain('按本单付款')
    expect(usageGuide('/receipt-order').note).toContain('旧账优先')
    expect(usageGuide('/transfer-order').summary).toContain('调出仓减少')
    expect(usageGuide('/inventory-check').summary).toContain('差额')
  })
  it('links only to granted destinations and keeps analytics and business actions distinct', () => {
    for (const [from, to] of [
      ['/report/purchase/order-followup', '/purchase-booking-report'],
      ['/sales-order', '/sales-order-report'], ['/sales-order-report', '/sales-order'],
      ['/warehouse-manage', '/inventory-query'], ['/inventory-query', '/report/warehouse/receipt-detail'],
      ['/report/sales/receipt', '/receipt-order'], ['/other-inbound', '/other-inbound-report']
    ]) {
      expect(relatedAction(from, new Set([to]))?.path).toBe(to)
      expect(relatedAction(from, new Set([from]))).toBeUndefined()
    }
    expect(relatedAction('/payment-order', new Set(['/payment-order-report']))).toBeUndefined()
    expect(relatedAction('/report/sales/order-followup', new Set(['/sales-order-report']))).toBeUndefined()
  })
  it('explains template configuration and password preservation without claiming system-wide completion', () => {
    expect(usageGuide('/sysmanage/import').summary).toContain('到对应的业务页面导入')
    expect(usageGuide('/sysmanage/import').note).toContain('旧文件失效只影响该文件')
    expect(usageGuide('/user-manage').steps.join('')).toContain('密码留空表示保持原密码')
    expect(usageGuide('/report/purchase/summary').group).toBe('报表查询')
  })
})
