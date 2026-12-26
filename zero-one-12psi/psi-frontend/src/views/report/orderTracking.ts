import type { SearchFormData } from '@/components/goodSearchConpoent/type'
import type {
  PurchaseOrderTrackingFormUsingGetParams,
  SalesOrderTrackingFormUsingGetParams
} from '@/apis/openapi-apifox/types'

export type TrackingKind = 'purchase' | 'sales'
export type ApprovalScope = 'approved' | 'draft' | 'all'
type Params = PurchaseOrderTrackingFormUsingGetParams & SalesOrderTrackingFormUsingGetParams & { examine?: 0 | 1 }

export function trackingParams(kind: TrackingKind, form: SearchFormData, pageIndex: number, pageSize: number,
  scope: ApprovalScope = 'approved'): Params {
  const params: Params = { pageIndex, pageSize, type: form.sortType === '商品排序' ? 1 : 0 }
  if (scope !== 'all') params.examine = scope === 'approved' ? 1 : 0
  if (form.goods) params.goods = form.goods
  if (form.number) params.number = form.number
  if (kind === 'sales' && form.customer) params.customer = form.customer
  if (kind === 'purchase' && form.supplier) params.supplier = form.supplier
  if (form.warehouse) params.warehouse = form.warehouse
  if (form.startTime) params.begintime = form.startTime
  if (form.endTime) params.endtime = form.endTime
  if (form.startArrival) params.beginarrival = form.startArrival
  if (form.endArrival) params.endarrival = form.endArrival
  if (form.state !== '' && form.state != null) params.state = Number(form.state) as Params['state']
  return params
}

type Source = Record<string, unknown>
const dateText = (value: unknown) => String(value ?? '').slice(0, 10)

function storageStatus(item: Source, kind: TrackingKind) {
  if (Number(item.state) === 3) return '已关闭'
  const state = item.itemState ?? item.state
  const labels = kind === 'purchase' ? ['未入库', '部分入库', '已入库'] : ['未出库', '部分出库', '已出库']
  return state == null ? '-' : labels[Number(state)] ?? '-'
}

function detail(item: Source, kind: TrackingKind) {
  return {
    orgName: String(item.frameName ?? item.frame ?? ''),
    supplierName: String(item.supplierName ?? item.supplier ?? ''),
    customerName: String(item.customerName ?? item.customer ?? ''),
    orderDate: dateText(item.time),
    orderNo: String(item.number ?? ''),
    approval: item.examine == null ? '—' : Number(item.examine) === 1 ? '已审核' : '未审核',
    productName: String(item.goodsName ?? item.goods ?? ''),
    auxiliaryAttr: String(item.attr ?? ''),
    warehouse: String(item.warehouseName ?? item.warehouse ?? ''),
    unit: String(item.unit ?? ''),
    unitPrice: Number(item.price) || 0,
    quantity: Number(item.nums) || 0,
    amount: Number(item.total) || 0,
    storageStatus: storageStatus(item, kind),
    unstockedQuantity: Number(item.unstockedQuantity) || 0,
    unstockedAmount: Number(item.unstockedAmount) || 0,
    arrivalDate: dateText(item.arrival),
    remark: String(item.itemRemark ?? '')
  }
}

// 按单据时，单号和往来单位在父行。按商品时，商品和仓库在父行。
// 直接保留接口的分组和顺序，避免把同名商品或同号单据再次合并。
export function trackingRows(rows: unknown[], kind: TrackingKind, type: 0 | 1) {
  const groups = new Map<string, ReturnType<typeof detail>[]>()
  for (const [index, source] of (rows as Source[]).entries()) {
    const { items, ...parent } = source
    if (Array.isArray(items)) {
      if (items.length) groups.set('group-' + index, items.map(line => detail({ ...parent, ...line }, kind)))
      continue
    }
    // 兼容旧接口直接返回的明细列表。
    const line = detail(parent, kind)
    const key = JSON.stringify(type === 1
      ? [line.productName, line.auxiliaryAttr, line.warehouse]
      : [line.orgName, line.supplierName, line.customerName, line.orderNo])
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(line)
  }
  return Array.from(groups.values(), (lines, index) => ({
    ...lines[0],
    approval: lines.every(line => line.approval === lines[0].approval) ? lines[0].approval : '含未审核',
    id: `group-${type}-${index}`,
    isChild: false,
    children: lines.map((row, i) => ({ ...row, id: `item-${type}-${index}-${i}`, isChild: true }))
  }))
}

export function dateRange(values: string[]) {
  const valid = values.filter(value => /^\d{4}-\d{2}-\d{2}$/.test(value)).sort()
  if (!valid.length) return '-'
  const last = valid[valid.length - 1]
  return valid[0] === last ? last : `${valid[0]} ~ ${last}`
}
