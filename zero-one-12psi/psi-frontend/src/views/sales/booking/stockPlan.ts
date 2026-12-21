import { computed, onActivated, onDeactivated, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { useHttp } from '@/plugins/http'

export type Pick = { warehouse: string; name: string; nums: number }
export type StockPlan = {
  available: number
  picks: Pick[]
  moves: Pick[]
  shortage: number
  warning?: string
  batch?: boolean
  serial?: boolean
  service?: boolean
  shortageReason?: 'NO_STOCK' | 'RESERVED' | 'IN_ORDER' | 'OTHER_ORG' | 'MISSING_WAREHOUSE'
}

export function availability(plan: StockPlan | undefined, unit: string) {
  if (!plan) return '待查询'
  if (plan.warning) return '需核对'
  if (plan.service) return '服务商品'
  return plan.available + ' ' + unit
}

export function stockReason(plan: StockPlan) {
  if (plan.warning) return plan.warning
  if (plan.service) return '无需出库'
  if (plan.available > 0) return ''
  if (plan.moves.length) return '其他仓可调入'
  switch (plan.shortageReason) {
    case 'RESERVED': return '已被待出库单占用'
    case 'IN_ORDER': return '已分给本单其他行'
    case 'OTHER_ORG': return '库存属于其他组织'
    case 'MISSING_WAREHOUSE': return '库存缺少有效仓库'
    default: return '本组织暂无现货'
  }
}

export function describePlan(plan: StockPlan, unit: string) {
  if (plan.warning) return plan.warning
  if (plan.service) return '服务商品，无需扣减实物库存'
  const parts = plan.picks.map(p => p.name + ' 发 ' + p.nums + ' ' + unit)
  if (!parts.length && !plan.moves.length) parts.push(stockReason(plan))
  for (const p of plan.moves) parts.push('从' + p.name + ' 调入 ' + p.nums + ' ' + unit)
  if (plan.shortage > 0) parts.push('还缺 ' + plan.shortage + ' ' + unit)
  if (plan.picks.length && (plan.batch || plan.serial))
    parts.push('出库时核对' + [plan.batch && '批次', plan.serial && '序列号'].filter(Boolean).join('和'))
  return parts.join(' · ')
}

export type StockRow = { goodsId: string; attr: string; unit: string; warehouse: string; quantity: number }
// Existing lines with the same product compete for stock. Keep them with their
// candidate even at the 200-line API boundary. Products are unique on a picker page.
export function previewBatches(rows: StockRow[], existing: StockRow[]) {
  const batches: {rows: StockRow[]; indices: number[]}[] = []
  for (const row of rows) {
    const matching = existing.filter(line => line.goodsId === row.goodsId)
    let batch = batches[batches.length - 1]
    if (!batch || batch.rows.length + matching.length >= 200) {
      batch = {rows: [], indices: []}
      batches.push(batch)
    }
    batch.rows.push(...matching, row)
    batch.indices.push(batch.rows.length - 1)
  }
  return batches
}

export function useStockPlan(lines: Ref<StockRow[]>, approved: Ref<boolean>, existing?: Ref<StockRow[]>) {
  const plans = ref<StockPlan[]>([])
  const loading = ref(false)
  const error = ref('')
  const http = useHttp()
  const needs = computed(() => {
    if (approved.value || !lines.value.length) return []
    const batches = existing ? previewBatches(lines.value, existing.value) :
      [{rows:lines.value, indices:lines.value.map((_, i) => i)}]
    return batches.map(({rows, indices}) => ({
      indices,
      data:rows.map(row => ({
        goods:row.goodsId, attr:row.attr, unit:row.unit, warehouse:row.warehouse || '', nums:row.quantity
      }))
    }))
  })
  let version = 0
  let timer: ReturnType<typeof setTimeout>
  function refresh(now = true) {
    const seq = ++version
    clearTimeout(timer)
    const batches = needs.value
    plans.value = []
    error.value = ''
    loading.value = false
    if (!batches.length) return
    if (batches.some(batch => batch.data.some(line => !line.goods || !(line.nums > 0)))) {
      error.value = '请核对商品和订购数量'
      return
    }
    loading.value = true
    timer = setTimeout(async () => {
      try {
        const result: StockPlan[] = []
        for (const { data, indices } of batches) {
          const r = await http.post<StockPlan[]>('/sale/order/stock-plan', data, {showLoading:false})
          if (seq !== version) return
          if (r.code !== 10000 || !Array.isArray(r.data) || r.data.length !== data.length ||
              r.data.some(p => !p || !Number.isFinite(p.available) || !Array.isArray(p.picks) || !Array.isArray(p.moves)))
            throw new Error(r.code !== 10000 && r.message || '暂时无法获取配货建议')
          for (const index of indices) result.push(r.data[index])
        }
        plans.value = result
      } catch (e) {
        if (seq === version) error.value = e instanceof Error ? e.message : '暂时无法获取配货建议'
      } finally {
        if (seq === version) loading.value = false
      }
    }, now ? 0 : 250)
  }
  watch(needs, () => refresh(false), {immediate:true})
  let suspended = false
  onDeactivated(() => {
    suspended = true
    version++
    clearTimeout(timer)
  })
  onActivated(() => {
    if (suspended) refresh()
    suspended = false
  })
  onBeforeUnmount(() => { version++; clearTimeout(timer) })
  return { plans, loading, error, refresh }
}
