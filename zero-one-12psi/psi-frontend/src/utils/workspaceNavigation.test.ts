import { describe, expect, it } from 'vitest'
import { navigationEntries, sidebarGroups, usageGuide } from './workspaceNavigation'
import { documentTask, matchingEntries, pageLabel } from './documentTasks'
import type { Menu } from '@/apis/login/type'

describe('workspace navigation', () => {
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
    expect(matchingEntries(results, '出库')).toEqual([])
    expect(matchingEntries(navigationEntries([{ ...item, hasReport:false }], () => true), '查单')).toEqual([])
  })
  it('explains template configuration and password preservation without claiming system-wide completion', () => {
    expect(usageGuide('/sysmanage/import').summary).toContain('到对应的业务页面导入')
    expect(usageGuide('/sysmanage/import').note).toContain('旧文件失效只影响该文件')
    expect(usageGuide('/user-manage').steps.join('')).toContain('密码留空表示保持原密码')
    expect(usageGuide('/report/purchase/summary').group).toBe('报表查询')
  })
})
