import { describe, expect, it } from 'vitest'
import { numberLookups } from './documentTasks'

const paths = ['/purchase-booking-report', '/purchase-order-report', '/sales-booking-report', '/sales-order-report']
const all = new Set(paths)

describe('workspace number search', () => {
  it.each([
    ['CGDD20261201X', 0], ['ZCGDD123', 0], ['CG179412AB-003', 0], ['CGD2026', 1], ['ZCGD25101', 1],
    ['SO202612', 2], ['XSDD20261', 2], ['RSOR26001', 2], ['ZXSDD2510', 2],
    ['XSD20261', 3], ['ZXSD25102', 3], ['SELL-BJ-202503-008', 3], ['SEL-202509', 3]
  ] as const)('recognises %s and respects register access', (number, index) => {
    expect(numberLookups(all, '  ' + number + ' ')).toMatchObject([{ path: paths[index], number }])
    expect(numberLookups(new Set(paths.filter(p => p !== paths[index])), number)).toEqual([])
  })

  it('offers a choice for old numeric references and honours an explicit document type', () => {
    const allowed = new Set([paths[1], paths[3]])
    expect(numberLookups(allowed, '12345').map(o => o.path)).toEqual([...allowed])
    expect(numberLookups(allowed, '销售单： 12345')).toEqual([{ path: paths[3], name: '销售单', number: '12345' }])
    expect(numberLookups(allowed, '销售订单 12345')).toEqual([])
  })

  it('does not turn unrelated queries or URL fragments into destinations', () => {
    for (const keyword of ['付款', '库存查询', '', '订单 录入', 'PO123?next=/admin', 'A1#route', '2'.repeat(33)]) {
      expect(numberLookups(all, keyword)).toEqual([])
    }
  })
})
