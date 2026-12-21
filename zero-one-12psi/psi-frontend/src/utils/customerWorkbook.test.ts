import { describe, it, expect } from 'vitest'
import { utils, write } from 'xlsx'
import { customerExportSheet, customerHeaders, parseCustomerWorkbook } from './customerWorkbook'

function workbook(rows: unknown[][]): ArrayBuffer {
  const book = utils.book_new()
  utils.book_append_sheet(book, utils.aoa_to_sheet(rows), '客户')
  return write(book, { type: 'array', bookType: 'xlsx' })
}
describe('customer Excel import', () => {
  it('accepts multiple unnumbered rows alongside existing external codes', () => {
    const rows = parseCustomerWorkbook(workbook([customerHeaders, ['', '甲'], ['  ', '乙'], ['0001', '丙']]))
    expect(rows.map(row => row.number)).toEqual(['', '', '0001'])
    expect(() => parseCustomerWorkbook(workbook([customerHeaders, ['k1', '甲'], ['K1', '乙']]))).toThrow('重复')
  })
  it('preserves leading zeroes, contacts and banking fields', () => {
    const rows = parseCustomerWorkbook(workbook([customerHeaders, ['001', '客户', '', '', '联系人', '00123', '地址', '银行', '00012', '税号', '备注']]))
    expect(rows[0]).toMatchObject({ number: '001', category: '常规类别', bank_account: '00012', remark: '备注', contacts: [{ name: '联系人', phone: '00123', address: '地址', isMain: true }] })
  })
  it('rejects another module template', () => {
    expect(() => parseCustomerWorkbook(workbook([['供应商编号', '供应商名称']]))).toThrow('表头不匹配')
  })
  it('rejects missing required fields and duplicate codes', () => {
    expect(() => parseCustomerWorkbook(workbook([customerHeaders, ['001', '']]))).toThrow('必填')
    expect(() => parseCustomerWorkbook(workbook([customerHeaders, ['001', '甲'], ['001', '乙']]))).toThrow('重复')
  })
  it('rejects an empty template', () => {
    expect(() => parseCustomerWorkbook(workbook([customerHeaders]))).toThrow('1 至 500')
  })
})

describe('customer Excel export', () => {
  it('only includes the seven list columns and preserves text including leading zeroes', () => {
    const row = {
      code: '00012345678901234567', name: '客户名称', category: '批发', level: '一级',
      department: '总公司 / 华东大区 / 上海销售一部', owner: '同名（sales1）', remark: '=1+2',
      id: 'internal', bank_account: 'private'
    }
    const sheet = customerExportSheet([row])
    expect(utils.sheet_to_json(sheet, { header: 1 })).toEqual([
      ['客户编号', '客户名称', '客户类别', '客户等级', '所属组织', '跟进人', '备注'],
      [row.code, row.name, row.category, row.level, row.department, row.owner, row.remark]
    ])
    expect(sheet.A2.t).toBe('s')
    expect(sheet.G2.f).toBeUndefined()
    expect(sheet['!cols']?.[0].wch).toBeGreaterThan(row.code.length)
    expect(sheet['!cols']?.[4].wch).toBeGreaterThan(28)
    expect(sheet['!autofilter']?.ref).toBe('A1:G2')
  })
})
