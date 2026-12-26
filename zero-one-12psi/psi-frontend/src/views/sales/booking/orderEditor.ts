import type { SaleOrderData, SaleOrderDetailData } from '@/apis/sales/booking/salesBookApi'
import { receivingAmounts } from '@/utils/receivingAmounts'

export type Product = {
  id: string
  name: string
  code: string
  model?: string
  selectedAttr?: string
  unit: string
  salePrice?: number
  sell?: number
  quantity?: number
}

export function orderProduct(product: Product, warehouse: string) {
  return {
    goodsId: String(product.id),
    productName: product.name,
    productCode: product.code,
    spec: product.model || '',
    attr: product.selectedAttr || '',
    unit: product.unit,
    warehouse,
    price: Number(product.salePrice ?? product.sell ?? 0),
    quantity: Number(product.quantity ?? 1),
    taxRate: 0,
    discount: 0,
    remark: ''
  }
}

type Footer = {
  arrivalDate?: Date | string
  relatedPerson?: string
  relatedPersonName?: string
  remarks?: string
  logistics?: { key: string; name: string; number: string }
  documentAttachment?: Array<{ name?: string; url?: string; status?: string; response?: any }>
}

function localDay(day?: string | Date) {
  if (!day) return ''
  if (typeof day === 'string') return day.slice(0, 10)
  return [day.getFullYear(), String(day.getMonth() + 1).padStart(2,'0'), String(day.getDate()).padStart(2,'0')].join('-')
}

export function orderFooter(form: Footer | undefined, date: string) {
  const files = (form?.documentAttachment || []).map(file => {
    const uploaded = file.response?.data
    const url = file.url || (typeof uploaded === 'string' ? uploaded : uploaded?.url)
    return { name: file.name || '', url: url || '', pending: !!file.status && file.status !== 'success' }
  })
  const logistics = form?.logistics
  return {
    people: form?.relatedPerson || '',
    arrival: (localDay(form?.arrivalDate) || localDay(date)) + 'T00:00:00',
    logistics: logistics?.number ? JSON.stringify(logistics) : '',
    data: form?.remarks || '',
    file: JSON.stringify(files.map(({name, url}) => ({name, url}))),
    pending: files.some(file => !file.url || file.pending)
  }
}

export function restoreOrderFooter(form: Footer, order: SaleOrderData) {
  let logistics = { key: 'auto', name: '自动识别', number: order.logistics || '' }
  if (order.logistics?.startsWith('{')) {
    try { logistics = JSON.parse(order.logistics) } catch { /* Preserve historical plain text. */ }
  }
  const file = order.file || ''
  let files: Array<string | { name: string; url: string }> = []
  if (file) {
    try {
      const parsed = JSON.parse(file)
      files = Array.isArray(parsed) ? parsed : [parsed]
    } catch { files = file.split(',') }
  }
  Object.assign(form, {
    arrivalDate: localDay(order.arrival), relatedPerson: order.people || '',
    relatedPersonName: order.peopleName || order.people || '', remarks: order.data || '', logistics,
    documentAttachment: files.map(entry => typeof entry === 'string'
      ? { name: entry.split('/').pop(), url: entry, status: 'success' }
      : { ...entry, status: 'success' })
  })
}

export function reviewedLines(order: SaleOrderData, groups: SaleOrderDetailData[][]) {
  const lines = groups.find(group => group.length && group.every(line => line.pid === order.id))
  if (!order.version || !lines || lines[0].id !== order.version)
    throw new Error('订单明细已经变化，请刷新列表后重新打开')
  return lines
}

export function orderAmounts(price: number, qty: number, discount: number, rate: number) {
  if (![price,qty,discount,rate].every(v => Number.isFinite(v) && v>=0) || discount>100 || rate>100)
    return { amount: 0, taxAmount: 0, total: 0 }
  const { net, actual } = receivingAmounts(price, qty, discount, rate)
  return { amount: net, taxAmount: +(actual-net).toFixed(4), total: actual }
}
