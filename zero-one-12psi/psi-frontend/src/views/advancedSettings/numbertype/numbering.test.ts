import { describe, expect, it } from 'vitest'
import { documentTypes, filterNumbers, isInitialRow, toRecord } from './numbering'

describe('document number display', () => {
  it('has unique prefixes for all 15 supported types', () => {
    const codes = documentTypes.flatMap(group => group.children.map(item => item.value))
    expect(codes).toHaveLength(15)
    expect(new Set(codes).size).toBe(codes.length)
  })

  it('distinguishes the initialization row from an issued number', () => {
    expect(isInitialRow({ number: 0, create_time: '0000' })).toBe(true)
    expect(isInitialRow({ number: 5, create_time: '0000' })).toBe(false)
    expect(toRecord({ number: 5, create_time: '0000' }, 'CGDD').code).toBe('')
    expect(() => toRecord({ number: 0, create_time: '20250105' }, 'CGDD')).toThrow()
  })

  it('uses the full identifier returned by the number service when available', () => {
    const data = { numberType: 'CGDD', number: 8, create_time: '20240229' }
    expect(toRecord(data, 'CGDD')).toMatchObject({ code: 'CGDD202402298', date: '2024-02-29' })
    expect(toRecord({ ...data, receipt: 'CGDD20240229008' }, 'CGDD').code).toBe('CGDD20240229008')
    expect(() => toRecord(data, 'XSDD')).toThrow()
  })

  it('does not invent an identifier for a missing or impossible date', () => {
    for (const raw of ['20230229', '00000000', '20251922', '']) {
      expect(toRecord({ number: 9, create_time: raw }, 'SKD')).toMatchObject({ code: '', date: '' })
    }
  })

  it('matches partial codes ignoring case and surrounding spaces', () => {
    const row = toRecord({ number: 37, create_time: '20251030' }, 'XSD')
    expect(filterNumbers([row], ' xSd20 ')).toEqual([row])
    expect(filterNumbers([row], '37')).toEqual([row])
    expect(filterNumbers([row], 'CGD')).toEqual([])
  })
})
