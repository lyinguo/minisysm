type Line = Record<string, unknown>
type Problem = Partial<Record<'warehouse' | 'storehouse' | 'quantity' | 'price' | 'batch' | 'mfd' | 'serial', string>>

export function serialNumbers(value: unknown) {
  return String(value || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean)
}

// Mirror MovementDrafts.decimal. A physical count of zero is valid, an empty count is not.
function decimalError(value: unknown, label: string, positive = false) {
  if (value == null || String(value).trim() === '') return '请填写' + label
  const number = Number(value)
  if (!Number.isFinite(number)) return '请输入有效数字'
  if (positive && number <= 0) return label + '必须大于 0'
  if (number < 0) return label + '不能小于 0'
  if (number > 99999999.9999 || Number(number.toFixed(4)) !== number) return '最多 8 位整数、4 位小数'
  return ''
}

export function validateMovement(lines: Line[], counting: boolean) {
  const serials = new Set<string>()
  const dimensions = new Set<string>()
  return lines.map(row => {
    const errors: Problem = {}
    if (!row.warehouse) errors.warehouse = counting ? '请选择盘点仓库' : '请选择调出仓库'
    if (!counting) {
      if (!row.storehouse) errors.storehouse = '请选择调入仓库'
      else if (String(row.warehouse) === String(row.storehouse)) errors.storehouse = '调入仓库不能与调出仓库相同'
    }
    const qty = counting ? row.counted : row.nums
    const quantity = decimalError(qty, counting ? '实盘数量' : '调拨数量', !counting)
    const price = decimalError(row.price, '单位成本')
    if (quantity) errors.quantity = quantity
    if (price) errors.price = price
    if (row.batchEnabled) {
      if (!String(row.batch || '').trim()) errors.batch = '请填写批次号'
      if (!row.mfd) errors.mfd = '请选择生产日期'
    }
    if (row.serialEnabled) {
      const numbers = serialNumbers(row.serialText)
      if (!quantity && numbers.length !== Number(qty)) errors.serial = '序列号数量应为 ' + qty + ' 个'
      for (const number of numbers) {
        const key = JSON.stringify([row.goods, number])
        if (serials.has(key)) errors.serial = '同一商品的序列号不能重复'
        serials.add(key)
      }
    }
    if (counting && row.warehouse && !errors.batch) {
      const key = JSON.stringify([row.goods, row.warehouse, row.attr || '', row.batch || ''])
      if (dimensions.has(key)) errors.warehouse = '此仓已有相同商品和批次，请合并数量'
      dimensions.add(key)
    }
    return errors
  })
}
