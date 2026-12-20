import { describe, expect, it } from 'vitest'
import { read, utils, write } from 'xlsx'
import { parseCustomerWorkbook } from '@/utils/customerWorkbook'
import { parseWarehouseWorkbook } from '@/utils/masterWorkbook'
import { importWorkbook, templates } from './businessTemplates'

describe('业务模板和填写示例', () => {
  it.each(templates)('$name 的第一张表留空，第二张表覆盖必填项', template => {
    const bytes = write(importWorkbook(template), { type: 'array', bookType: 'xlsx' })
    const book = read(bytes, { type: 'array' })
    expect(book.SheetNames).toHaveLength(2)
    const rows = utils.sheet_to_json(book.Sheets[book.SheetNames[0]], { header: 1 })
    expect(rows).toEqual([template.headers])
    const demo = utils.sheet_to_json<unknown[]>(book.Sheets['填写示例'], { header: 1 })
    expect(demo[0]).toEqual(template.headers)
    for (const key of template.required) {
      const index = template.headers.indexOf(key)
      expect(index).toBeGreaterThanOrEqual(0)
      expect(demo[1][index]).toBe(template.example[key])
      expect(demo[1][index]).toBeDefined()
      expect(demo[2][index]).toBe('必填')
    }
  })

  it.each([
    { name: '客户', parse: parseCustomerWorkbook },
    { name: '仓库', parse: parseWarehouseWorkbook }
  ])('$name 导入仅识别用户实际填写的行', ({ name, parse }) => {
    const template = templates.find(item => item.name === name)!
    const book = importWorkbook(template)
    const serialize = () => write(book, { type: 'array', bookType: 'xlsx' })
    expect(() => parse(serialize())).toThrow('1 至 500')
    utils.sheet_add_aoa(book.Sheets[book.SheetNames[0]], [['A100', '验收样例']], { origin: 'A2' })
    expect(parse(serialize())).toMatchObject([{ number: 'A100', name: '验收样例' }])
  })
})
