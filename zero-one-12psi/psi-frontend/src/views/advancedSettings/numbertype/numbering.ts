import type { ReceiptgetDTO } from '@/apis/advancedSettings/numbertype/type'

export const documentTypes = [
  {
    label: '采购',
    children: [
      { label: '采购订单', value: 'CGDD' },
      { label: '采购单', value: 'CGD' },
      { label: '采购退货单', value: 'CGTHD' }
    ]
  },
  {
    label: '销售',
    children: [
      { label: '销售订单', value: 'XSDD' },
      { label: '销售单', value: 'XSD' },
      { label: '销售退货单', value: 'XSTHD' }
    ]
  },
  {
    label: '仓库',
    children: [
      { label: '调拨单', value: 'DBD' },
      { label: '其它入库单', value: 'QTRKD' },
      { label: '其它出库单', value: 'QTCKD' }
    ]
  },
  {
    label: '资金',
    children: [
      { label: '收款单', value: 'SKD' },
      { label: '付款单', value: 'FKD' },
      { label: '核销单', value: 'HXD' },
      { label: '转账单', value: 'ZZD' },
      { label: '其它收入单', value: 'QTSRD' },
      { label: '其它支出单', value: 'QTZCD' }
    ]
  }
]

export interface NumberRecord {
  type: string
  serial: number
  date: string
  rawDate: string
  code: string
}

// 旧库会为部分类型保留 0 / 0000 的初始行，它们没有实际发号。
export function isInitialRow(item: ReceiptgetDTO) {
  return item.number === 0 && /^0*$/.test(item.create_time?.trim() ?? '')
}

export function toRecord(item: ReceiptgetDTO, type: string): NumberRecord {
  if (item.numberType && item.numberType !== type) throw new Error('单据类型不匹配')
  const rawDate = item.create_time ?? ''
  const serial = item.number
  if (serial == null || !Number.isSafeInteger(serial) || serial < 1) throw new Error('流水号异常')

  const digits = rawDate.trim()
  let date = ''
  if (/^\d{8}$/.test(digits)) {
    const formatted = digits.slice(0, 4) + '-' + digits.slice(4, 6) + '-' + digits.slice(6)
    const parsed = new Date(formatted)
    if (Number.isFinite(parsed.getTime()) && parsed.toISOString().startsWith(formatted)) date = formatted
  }
  // 与编号服务的查询格式一致。日期异常时不拼出一个看似可用的编号。
  const code = date ? (item.receipt?.trim() || type + digits + serial) : ''
  return { type, rawDate, serial, date, code }
}

export function filterNumbers(rows: NumberRecord[], keyword: string) {
  const term = keyword.trim().toUpperCase()
  return term ? rows.filter(row => row.code.toUpperCase().includes(term) || String(row.serial).includes(term)) : rows
}
