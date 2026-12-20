import { computed, ref } from 'vue'
import { useHttp } from '@/plugins/http'
import type { SaleOrderDetailData } from '@/apis/sales/booking/salesBookApi'

export interface Choice {
  id: string
  name: string
  number?: string
}
interface Choices {
  frame: string
  customers: Choice[]
  warehouses: Choice[]
}

export function useSalesChoices(kind: 'order' | 'sale') {
  const customers = ref<Choice[]>([])
  const warehouses = ref<Choice[]>([])
  const frame = ref('')
  const loading = ref(false)
  const error = ref('')
  let sequence = 0
  async function load(selected = '') {
    const request = ++sequence
    loading.value = true
    error.value = ''
    try {
      const result = await useHttp().get<Choices>('/sale/order/choices', {
        kind,
        frame: selected || undefined
      })
      if (request !== sequence) return false
      if (result.code !== 10000 || !result.data)
        throw new Error(result.message || '无法加载本组织的客户和仓库')
      if (!result.data.frame || !Array.isArray(result.data.customers) || !Array.isArray(result.data.warehouses))
        throw new Error('客户和仓库资料不完整，请重新加载')
      customers.value = result.data.customers
      warehouses.value = result.data.warehouses
      frame.value = result.data.frame
      return true
    } catch (e) {
      if (request !== sequence) return false
      customers.value = []
      warehouses.value = []
      error.value = e instanceof Error ? e.message : '加载失败，请核对制单组织和开单权限'
      return false
    } finally {
      if (request === sequence) loading.value = false
    }
  }
  const warehouseOptions = computed(() =>
    warehouses.value.map((w) => ({
      value: w.id,
      label: w.number ? `${w.name} (${w.number})` : w.name
    }))
  )
  return { frame, customers, warehouseOptions, loading, error, load }
}

export function orderItems(
  rows: Array<{
    goodsId?: string
    productName: string
    unit: string
    warehouse: string
    price: string | number
    quantity: string | number
    taxRate: string | number
    attr: string
    remark: string
    discount?: number
  }>
): SaleOrderDetailData[] {
  return rows
    .filter((row) => row.productName)
    .map((row) => ({
      goods: row.goodsId,
      unit: row.unit,
      warehouse: row.warehouse,
      price: Number(row.price),
      nums: Number(row.quantity),
      tax: Number(row.taxRate || 0),
      attr: row.attr,
      data: row.remark,
      discount: row.discount || 0
    }))
}
