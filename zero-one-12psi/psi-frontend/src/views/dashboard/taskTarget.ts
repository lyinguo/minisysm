export type Person = { id: string; name: string; login: string; department: string }
export type Task = {
  kind: string; category: string; id: string; code: string; title: string; stage: string
  ownerId: string; ownerName: string; login: string; department: string
  completed?: number; nextDate?: string; overdue?: number; dueToday?: number; urgent?: number
  note: string; revision: number; followed: number; updatedAt?: string
}
export const workQueues = [
  { id: 'overdue', label: '跟进逾期' }, { id: 'today', label: '今日跟进' },
  { id: 'approval', label: '待审核' }, { id: 'receive', label: '待收货' },
  { id: 'ship', label: '待发货' }, { id: 'collect', label: '待收款及退款到账' },
  { id: 'pay', label: '待付款及退给客户' }
] as const
export type Result = { queues?: Record<string, number>; admin: boolean; me: Person; owners?: Person[]; total: number; rows: Task[] }

type Target = { path: string; query: Record<string, string> }
type TaskKey = Pick<Task, 'kind' | 'id' | 'code' | 'stage'>

// Even when two historical documents share a number, only open the requested record.
export function source({ kind, id, code }: TaskKey): Target | undefined {
  if (!id) return
  switch (kind) {
    case 'bor': return { path: '/purchase-booking-report', query: { order: id } }
    case 'sor': return { path: '/sales-booking', query: { orderId: id } }
    case 'buy': return { path: '/purchase-order-report', query: { receipt: id, number: code } }
    case 'sell': return { path: '/sales-order-report', query: { sale: id, number: code } }
    case 'bre': return { path: '/purchase-return', query: { draft: id } }
    case 'sre': return { path: '/sales-return', query: { draft: id } }
    case 'imy': return { path: '/receipt-order', query: { receipt: id } }
    case 'omy': return { path: '/payment-order', query: { payment: id } }
    case 'entry': return { path: '/other-inbound', query: { id } }
    case 'extry': return { path: '/other-outbound', query: { id } }
    case 'swap': return { path: '/transfer-order', query: { id } }
    case 'count': return { path: '/inventory-check', query: { id } }
    case 'supplier':
    case 'customer': return { path: '/' + kind + '-manage', query: { partnerId: id, number: code } }
  }
}

const nextLabel: Record<string, string> = {
  待盘点: '去盘点', 待送审: '去送审', 待审核: '去审核',
  待收货: '去收货', 部分收货: '继续收货',
  待发货: '去发货', 部分发货: '继续发货',
  待付款: '去付款', 待收款: '去收款',
  待收退款: '核对退款', 待退客户款: '核对退款',
}

export function taskLabel(stage: string) {
  return nextLabel[stage] || '查看来源'
}

export function taskAction(row: TaskKey, admin: boolean, allowed: ReadonlySet<string>) {
  const target = admin && source(row)
  if (target && allowed.has(target.path)) {
    return { label: taskLabel(row.stage), target }
  }
  return {
    label: '查看任务',
    target: { path: '/work-tasks', query: { state: 'open', kind: row.kind, keyword: row.code } }
  }
}
