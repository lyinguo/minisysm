import { afterEach, describe, expect, it, vi } from 'vitest'
import { generateBillNumber, type BillPrefixType } from './billNumber'
import { documentTypes } from '@/views/advancedSettings/numbertype/numbering'

describe('automatic document identifiers', () => {
  afterEach(() => vi.useRealTimers())

  it('fits every business field including split suffixes and sorts within the same tick', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2030, 0, 2, 3, 4, 5, 6))
    const codes = Array.from({ length: 200 }, () => generateBillNumber('CGDD'))
    expect(codes[0]).toMatch(/^CGDD20300102030405006[A-Z0-9]{7}$/)
    expect(new Set(codes).size).toBe(codes.length)
    expect(codes).toEqual([...codes].sort())
    expect((codes[0] + '-001').length).toBeLessThanOrEqual(32)
    vi.setSystemTime(new Date(2020, 0, 1))
    expect(generateBillNumber('CGDD') > codes[codes.length - 1]!).toBe(true)
    for (const { value } of documentTypes.flatMap(g => g.children)) {
      const id = generateBillNumber(value as BillPrefixType)
      expect(id.startsWith(value)).toBe(true)
      expect(id.length).toBeLessThanOrEqual(32)
    }
  })
})
