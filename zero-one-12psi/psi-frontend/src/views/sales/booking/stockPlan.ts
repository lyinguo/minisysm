import { computed, onBeforeUnmount, ref, watch, type Ref } from 'vue'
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
}

export function describePlan(plan: StockPlan, unit: string) {
  if (plan.warning) return plan.warning
  if (plan.service) return '服务商品，无需扣减实物库存'
  const parts = plan.picks.map(p => p.name + ' 发 ' + p.nums + ' ' + unit)
  if (!parts.length) parts.push('当前无可发库存')
  for (const p of plan.moves) parts.push('从' + p.name + ' 调入 ' + p.nums + ' ' + unit)
  if (plan.shortage > 0) parts.push('还缺 ' + plan.shortage + ' ' + unit)
  if (plan.batch || plan.serial) parts.push('开销售单时需核对批次或序列号')
  return parts.join(' · ')
}

type Row = { goodsId: string; attr: string; unit: string; warehouse: string; quantity: number }
export function useStockPlan(lines: Ref<Row[]>, approved: Ref<boolean>) {
  const plans = ref<StockPlan[]>([])
  const loading = ref(false)
  const error = ref('')
  const http = useHttp()
  const needs = computed(() => approved.value ? [] : lines.value.map(row => ({
    goods:row.goodsId, attr:row.attr, unit:row.unit, warehouse:row.warehouse || '', nums:row.quantity
  })))
  let version = 0
  let timer: ReturnType<typeof setTimeout>
  function refresh(now = true) {
    const seq = ++version
    clearTimeout(timer)
    const data = needs.value
    plans.value = []
    error.value = ''
    loading.value = false
    if (!data.length || data.some(line => !line.goods || !(line.nums > 0))) return
    loading.value = true
    timer = setTimeout(async () => {
      try {
        const r = await http.post<StockPlan[]>('/sale/order/stock-plan', data, {showLoading:false})
        if (seq !== version) return
        if (r.code !== 10000 || !Array.isArray(r.data) || r.data.length !== data.length)
          throw new Error(r.message || '暂时无法获取配货建议')
        plans.value = r.data
      } catch (e) {
        if (seq === version) error.value = e instanceof Error ? e.message : '暂时无法获取配货建议'
      } finally {
        if (seq === version) loading.value = false
      }
    }, now ? 0 : 250)
  }
  watch(needs, () => refresh(false), {immediate:true})
  onBeforeUnmount(() => { version++; clearTimeout(timer) })
  return { plans, loading, error, refresh }
}
