import { useHttp } from '@/plugins/http'
import { ElMessage } from 'element-plus'
import type { StockPlan } from './booking/stockPlan'
import type { Router } from 'vue-router'

interface ApprovedOrder {
  id: string
  frame: string
  customer: string
  customerName: string
  number: string
  items: Array<{
    id: string
    plan: StockPlan
    destination?: string
    available: number
    goods: string
    name: string
    number: string
    buy?: number
    unit: string
    attr: string
    warehouse: string
    price: number
    tax: number
    discount: number
    nums: number
    data?: string
  }>
}
type Target = 'sale' | 'purchase' | 'transfer'
export function plannedItems(items: ApprovedOrder['items'], target: Target): ApprovedOrder['items'] {
  return items.flatMap(item => {
    if (!(item.available > 0)) return []
    const plan = item.plan
    if (!plan || plan.warning) throw new Error(plan?.warning || '配货信息已失效，请刷新库存')
    if (target === 'purchase') return plan.shortage > 0 ? [{...item, nums:plan.shortage}] : []
    return (target === 'transfer' ? plan.moves : plan.picks).map(p => ({
      ...item, warehouse:p.warehouse, destination:target === 'transfer' ? item.warehouse : undefined,
      nums:p.nums, available:p.nums
    }))
  })
}
// A one-time copy into a blank editor. Never use the customer as the supplier.
let transfer: { target: Target; order: ApprovedOrder } | undefined
let request = 0

export function clearOrderCopy() {
  request++
  transfer = undefined
}

export async function copyApprovedOrder(
  router: Router, id: string | undefined, target: Target,
  stillOpen: () => boolean = () => true,
  openInPlace?: (path: string) => ReturnType<Router['push']>
) {
  if (!id) return
  const source = router.currentRoute.value
  clearOrderCopy()
  const seq = request
  const current = () => seq === request && source === router.currentRoute.value && stillOpen()
  try {
    const result = await useHttp().get<ApprovedOrder>('/sale/order/approved', { id })
    if (!current()) return
    if (result.code !== 10000 || !result.data)
      throw new Error(result.message || '读取已审核订单失败')
    if (result.data.id !== id) throw new Error('销售订单已变化，请重新选择')
    const lines = plannedItems(result.data.items, target)
    if (!lines.length) {
      ElMessage.warning(target === 'purchase' ? '当前没有采购缺口' :
        target === 'transfer' ? '当前没有可调拨的库存' : '当前没有可发数量，请刷新配货结果')
      return
    }
    const path = { sale:'/sales-order', purchase:'/purchase-booking', transfer:'/transfer-order' }[target]
    transfer = { target, order: { ...result.data, items: lines } }
    const failure = await (openInPlace ? openInPlace(path) : router.push(path))
    // A superseded navigation may settle after a newer handoff to the same editor.
    if (seq !== request) return
    if (failure || (openInPlace ? !current() : router.currentRoute.value.path !== path)) {
      transfer = undefined
      return
    }
    return true
  } catch (error) {
    if (seq !== request) return
    transfer = undefined
    if (current()) ElMessage.error(error instanceof Error ? error.message : '无法带入订单')
  }
}
export function takeOrder(target: Target, hasInput: boolean) {
  if (transfer?.target !== target) return
  const { order } = transfer
  transfer = undefined
  if (hasInput) {
    ElMessage.warning('当前页面有未清空的单据，已保留原内容。请先处理完再从销售订单带入。')
    return
  }
  return order
}
