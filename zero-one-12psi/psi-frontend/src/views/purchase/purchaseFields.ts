import { nextTick, type Ref } from 'vue'
import { receivingAmounts } from '@/utils/receivingAmounts'

export const numericFields = [
  { key: 'price', name: '单价', label: '单价', precision: 4, required: true },
  { key: 'quantity', name: '数量', label: '数量', precision: 4, required: true },
  { key: 'taxRate', name: '税率', label: '税率 %', precision: 2, required: false }
] as const
export const amountLimit = 99_999_999.9999
export function numericError(value: unknown, field: typeof numericFields[number]) {
  if (value == null || String(value).trim() === '') return field.required ? '请填写' + field.name : ''
  const number = Number(value)
  if (!Number.isFinite(number)) return '请填写有效数字'
  if (field.key === 'taxRate' && (number < 0 || number > 100)) return '税率应在 0 到 100 之间'
  if (field.key === 'quantity' && number <= 0) return '数量必须大于 0'
  if (number < 0) return '单价不能为负'
  if (number > amountLimit) return '整数部分最多 8 位'
  if (Number(number.toFixed(field.precision)) !== number) return '最多 ' + field.precision + ' 位小数'
  return ''
}
export function amounts(row: Record<string, unknown>) {
  // A temporarily invalid input must not crash the live preview.
  if (numericFields.some(field => numericError(row[field.key], field))) return { net: 0, total: 0, tax: 0 }
  const { net, actual } = receivingAmounts(
    Number(row.price), Number(row.quantity), Number(row.discount || 0), Number(row.taxRate || 0)
  )
  return { net, total: actual, tax: Number((actual - net).toFixed(4)) }
}

export function fieldState(message: string | undefined, key: string) {
  return message ? {
    class: 'field-error', role: 'group', tabindex: -1, 'aria-invalid': true,
    'aria-describedby': key
  } : {}
}
export async function locateError(entry: Ref<HTMLElement | undefined>) {
  await nextTick()
  const item = entry.value?.querySelector<HTMLElement>('.field-error')
  if (!item) return
  const control = item.querySelector<HTMLElement>('input:not([disabled]):not([type=hidden]), button:not([disabled])')
  item.scrollIntoView?.({ block: 'center', inline: 'nearest' })
  const target = control ?? item
  target.focus({ preventScroll: true })
}
