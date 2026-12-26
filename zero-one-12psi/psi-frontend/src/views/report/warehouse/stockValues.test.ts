import { describe, expect, it } from 'vitest'
import { formatStockValue, stockValue } from './stockValues'

describe('库存余额和收发明细', () => {
  it('保留零库存、负数和库存的小数精度', () => {
    expect(formatStockValue(stockValue(0))).toBe('0.00')
    expect(formatStockValue(stockValue('0.0000'))).toBe('0.00')
    expect(formatStockValue(stockValue('0.0001'))).toBe('0.0001')
    expect(formatStockValue(stockValue(-12.3456))).toBe('-12.3456')
  })

  it('缺失的结存和未发生的收发显示横线', () => {
    for (const value of [undefined, null, '', ' ', 'invalid', NaN, Infinity, false]) {
      expect(formatStockValue(stockValue(value))).toBe('—')
    }
  })
})
