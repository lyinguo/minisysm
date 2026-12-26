import { actionWords } from './workspaceActions'
import type { Menu } from '@/apis/login/type'

export const taskGroups = ['采购', '销售', '仓库', '资金'] as const
type DocumentTask = {
  group: (typeof taskGroups)[number]
  name: string
  purpose: string
  keywords: string
}

// Only these destinations open a document register. A custom reportHref may point to analytics.
const tasks: Record<string, DocumentTask> = {
  '/purchase-booking-report': { group: '采购', name: '采购订单', purpose: '审批与收货进度', keywords: '采购审核 采购审批 送审 撤回 待审核 到货 收货入库' },
  '/purchase-order-report': { group: '采购', name: '采购单', purpose: '入库与待付款', keywords: '采购入库 核对 审核入库 反审核 应付 按单付款' },
  '/purchase-return-report': { group: '采购', name: '采购退货单', purpose: '退货与退款记录', keywords: '退货出库 核对 审核 反审核' },
  '/sales-booking-report': { group: '销售', name: '销售订单', purpose: '订单审核与发货进度', keywords: '销售审核 销售审批 待发货 配货 缺货 开销售单' },
  '/sales-order-report': { group: '销售', name: '销售单', purpose: '出库与销售明细', keywords: '销售出库 核对 审核出库 反审核 发货' },
  '/sales-return-report': { group: '销售', name: '销售退货单', purpose: '退货与退款记录', keywords: '退货入库 核对 审核 反审核' },
  '/transfer-order-report': { group: '仓库', name: '调拨单', purpose: '跨仓调拨记录', keywords: '移库 调仓 调出 调入 审核 反审核' },
  '/other-inbound-report': { group: '仓库', name: '其他入库单', purpose: '其他入库记录', keywords: '入库审核 反审核' },
  '/other-outbound-report': { group: '仓库', name: '其他出库单', purpose: '其他出库记录', keywords: '出库审核 反审核' },
  '/receipt-order-report': { group: '资金', name: '收款单', purpose: '客户收款与核销', keywords: '收款审核 应收 回款 反审核' },
  '/payment-order-report': { group: '资金', name: '付款单', purpose: '供应商付款与核销', keywords: '付款审核 应付 供应商结算 反审核' },
  '/transfer-account-report': { group: '资金', name: '转账单', purpose: '账户调拨记录', keywords: '银行转账 转出 转入' },
  '/writeoff-order-report': { group: '资金', name: '核销单', purpose: '往来核销记录', keywords: '冲抵 抵扣' },
  '/other-income-report': { group: '资金', name: '其它收入单', purpose: '其他收入明细', keywords: '非销售收入' },
  '/other-expense-report': { group: '资金', name: '其它支出单', purpose: '其他支出明细', keywords: '非采购支出' }
}

const purposes = new Map([
  ['/purchase-booking', '订货'], ['/purchase-order', '入库'],
  ['/sales-booking', '接单'], ['/sales-order', '出库']
])

export function tradePurpose(path?: string) {
  return purposes.get(path || '') || ''
}

export function documentTask(path: string): DocumentTask | undefined {
  return Object.prototype.hasOwnProperty.call(tasks, path) ? tasks[path] : undefined
}

export function reportPath(item: Menu) {
  return item.reportHref || (item.href ? item.href + '-report' : '')
}

export function pageLabel(path: string, label: string) {
  const task = documentTask(path)
  return task ? task.name + ' · 查单' : label
}

export function matchingEntries<T extends { label: string; group: string; path: string }>(
  entries: T[], keyword: string
) {
  const words = keyword.toLowerCase().trim().split(/\s+/).filter(Boolean)
  if (!words.length) return entries
  return entries.filter(entry => {
    const task = documentTask(entry.path)
    const extra = task ? [task.name + '报表', task.purpose, task.keywords, '已保存 单据处理 查单 列表 草稿'] : []
    const text = [entry.group, entry.label, tradePurpose(entry.path), actionWords(entry.path), ...extra].join(' ').toLowerCase()
    return words.every(word => text.includes(word))
  })
}

// A pasted bill number only opens an authorised register with a search filter.
const tradeRegisters = [
  { path: '/purchase-booking-report', prefix: /^(?:Z?CGDD|CG|PO)\d/i },
  { path: '/purchase-order-report', prefix: /^Z?CGD\d/i },
  { path: '/sales-booking-report', prefix: /^(?:Z?XSDD|SO|RSOR)\d/i },
  { path: '/sales-order-report', prefix: /^(?:Z?XSD|XS|SELL?(?:-[A-Z]+)?-?)\d/i }
]
export function numberLookups(allowed: ReadonlySet<string>, keyword: string) {
  const text = keyword.trim()
  const explicit = /^(采购订单|采购单|销售订单|销售单)[\s:：]+(.+)$/.exec(text)
  const number = (explicit?.[2] || text).trim()
  if (!/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,31}$/.test(number) || (!explicit && !/\d/.test(number))) return []
  const target = tradeRegisters.find(item => explicit
    ? tasks[item.path].name === explicit[1] : item.prefix.test(number))
  return tradeRegisters
    .filter(item => allowed.has(item.path) && (!target || target === item))
    .map(({path}) => ({ path, name: tasks[path].name, number }))
}
