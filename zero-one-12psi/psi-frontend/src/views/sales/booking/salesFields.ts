import { nextTick } from 'vue'

interface Line {
  goodsId?: string
  productName: string
  unit: string
  warehouse: string
  price: number | string
  quantity: number | string
  taxRate: number | string
  discount?: number
  available?: number
  batchEnabled?: boolean
  batch?: string
  mfd?: string
  serialEnabled?: boolean
  serialText?: string
}

type Field = 'product' | 'warehouse' | 'price' | 'quantity' | 'taxRate' | 'discount' | 'batch' | 'mfd' | 'serial'
type Errors = Partial<Record<Field, string>>

export function serialNumbers(text?: string) {
  return text?.split(/\r?\n/).map(value => value.trim()).filter(Boolean) || []
}

function numeric(value: unknown) {
  return value != null && String(value).trim() !== '' && Number.isFinite(Number(value))
}

export function checkLine(row: Line, warehouses: ReadonlyMap<string, string>, mode: 'booking' | 'direct' | 'linked') {
  const errors: Errors = {}
  if (!row.goodsId || !row.productName?.trim() || !row.unit?.trim())
    errors.product = mode === 'linked' ? '商品信息不完整，请返回原订单核对' : '请核对商品和单位，移除后重新添加'
  if (row.warehouse ? !warehouses.has(row.warehouse) : mode !== 'booking')
    errors.warehouse = mode === 'linked' ? '仓库已不可用，请返回原订单重新配货'
      : mode === 'booking' ? '仓库已失效，请清空或重新选择' : '请选择发货仓库'
  if (!numeric(row.quantity) || Number(row.quantity) <= 0) errors.quantity = '数量必须大于 0'
  else if (row.available != null && Number(row.quantity) > row.available)
    errors.quantity = '本次最多可开 ' + row.available + ' ' + row.unit
  if (!numeric(row.price) || Number(row.price) < 0) errors.price = '请填写非负单价'
  if (!numeric(row.taxRate) || Number(row.taxRate) < 0 || Number(row.taxRate) > 100)
    errors.taxRate = '税率须在 0 到 100 之间'
  if (mode === 'booking' && (!numeric(row.discount) || Number(row.discount) < 0 || Number(row.discount) > 100))
    errors.discount = '折扣率须在 0 到 100 之间'
  if (row.batchEnabled) {
    if (!row.batch?.trim()) errors.batch = '请填写实际出库批次号'
    if (!row.mfd) errors.mfd = '请选择批次生产日期'
  }
  if (row.serialEnabled) {
    const values = serialNumbers(row.serialText)
    if (!values.length) errors.serial = '请填写出库序列号，每行一个'
    else if (new Set(values).size !== values.length) errors.serial = '同一行的出库序列号不能重复'
  }
  return errors
}

export async function focusSalesError(entry?: HTMLElement) {
  await nextTick()
  const field = entry?.querySelector<HTMLElement>('.field-error, .el-form-item.is-error')
  if (!field) return
  const target = field.matches('details') ? field.querySelector('summary') :
    field.querySelector<HTMLElement>('input:not(:disabled):not([type=hidden]), textarea:not(:disabled), button:not(:disabled)')
  field.scrollIntoView?.({block: 'center', inline: 'center'})
  const focusable = target || field
  focusable.focus({ preventScroll: true })
}
