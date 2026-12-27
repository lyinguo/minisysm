import { computed, onMounted, onUnmounted, ref } from 'vue'

export function useRegisterLayout() {
  const registerGrid = ref<HTMLElement>()
  const width = ref(0)
  let observer: ResizeObserver | undefined
  onMounted(() => {
    if (!registerGrid.value) return
    width.value = registerGrid.value.clientWidth
    if (typeof ResizeObserver === 'undefined') return
    observer = new ResizeObserver(([entry]) => {
      const nextWidth = Math.floor(entry.contentRect.width)
      if (!nextWidth) return
      // Navigating back from the fixed action column may leave the row scrolled
      // past its document number. Start a narrow layout at the summary column.
      if (nextWidth <= 650 && nextWidth !== width.value) {
        const scroll = registerGrid.value?.querySelector('.el-table__body-wrapper .el-scrollbar__wrap')
        if (scroll) scroll.scrollLeft = 0
      }
      width.value = nextWidth
    })
    observer.observe(registerGrid.value)
  })
  onUnmounted(() => observer?.disconnect())
  const compact = computed(() => width.value > 0 && width.value <= 650)
  // Reserve the selection and action columns. Secondary fields remain reachable by scrolling.
  const summaryWidth = computed(() => Math.max(130, width.value - 42 - 108))
  return { registerGrid, compact, summaryWidth }
}

export interface Column {
  prop: string
  label: string
  width: number
  sortable?: boolean
  type?: 'amount' | 'stage' | 'date' | 'number'
}

const column = (prop: string, label: string, width: number, type?: Column['type'], sortable = false): Column =>
  ({ prop, label, width, type, sortable })
const amount = (prop: string, label: string) => column(prop, label, 120, 'amount', true)
const day = (prop: string, label: string) => column(prop, label, 136, 'date', true)
const stage = (prop: string, label: string) => column(prop, label, 92, 'stage')
const number = (prop: string) => column(prop, '单据编号', 236, 'number', true)

export function bookingColumns(sales: boolean) {
  return [
    sales ? column('customerName', '客户', 160) : column('supplier', '供应商', 160),
    stage(sales ? 'examineText' : 'auditStatus', '审核状态'),
    stage(sales ? 'stateText' : 'stockStatus', sales ? '出库状态' : '入库状态'),
    day(sales ? 'arrival' : 'arrivalDate', sales ? '预计交货日期' : '预计到货日期'),
    number(sales ? 'number' : 'orderNo'),
    amount(sales ? 'actual' : 'realAmount', '实际金额'),
    day(sales ? 'time' : 'date', '单据日期'),
    amount(sales ? 'total' : 'amount', '单据金额'),
    column(sales ? 'frame' : 'org', '所属组织', 138),
    ...(sales ? [column('customerNumber', '客户编号', 155)] : []),
    column(sales ? 'people' : 'contact', '关联人员', 120),
    column(sales ? 'user' : 'maker', '制单人', 112),
    column(sales ? 'data' : 'remark', '备注信息', 175)
  ]
}

export function billColumns(sales: boolean) {
  return [
    sales ? column('customer', '客户', 160) : column('supplier', '供应商', 160),
    stage('checkStatus', '核对状态'), stage('auditStatus', '审核状态'),
    amount('realAmount', '实际金额'), number('billNo'),
    day('billTime', '单据日期'),
    amount(sales ? 'receiptAmount' : 'paymentAmount', sales ? '单据收款' : '单据付款'),
    ...(!sales ? [amount('writeoffAmount', '核销金额'), column('stockStatus', '库存流水', 120)] : []),
    amount('billAmount', '单据金额'), amount('feeAmount', '单据费用'),
    column('org', '所属组织', 138), column('relatedPerson', '关联人员', 120)
  ]
}

const money = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 4 })
export function registerValue(col: Column, value: unknown) {
  if (value == null || value === '') return '—'
  if (col.type === 'amount' && Number.isFinite(Number(value))) return money.format(Number(value))
  if (col.type === 'date') return String(value).split(/[T ]/)[0]
  return String(value)
}

export function stageTone(value: string) {
  if (['已核对', '已审核', '已入库', '已出库', '全部入库', '全部出库'].includes(value)) return 'done'
  if (value === '待审核' || value?.startsWith('部分')) return 'pending'
  return 'normal'
}
