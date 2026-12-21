import { describe, expect, it } from 'vitest'
import { documentTypes, toRecord } from './numbering'

describe('document number display', () => {
  it('has unique prefixes for all 16 supported types', () => {
    const codes = documentTypes.flatMap(group => group.children.map(item => item.value))
    expect(codes).toHaveLength(16)
    expect(new Set(codes).size).toBe(codes.length)
  })

  it('uses the saved business number as-is and never invents one', () => {
    const item = { numberType: 'CGDD', receipt: 'CG202610-new-001', create_time: '20260208' }
    expect(toRecord(item, 'CGDD', false)).toMatchObject({ code: item.receipt, date: '2026-02-08' })
    expect(toRecord({ ...item, create_time: '' }, 'CGDD', false).code).toBe(item.receipt)
    expect(() => toRecord({ number: 12 }, 'CGDD', false)).toThrow()
    expect(() => toRecord(item, 'XSDD', false)).toThrow()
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
})
