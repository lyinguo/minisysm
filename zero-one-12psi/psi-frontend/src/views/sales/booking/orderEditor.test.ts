import { describe, expect, it } from 'vitest'
import { orderAmounts, orderFooter, restoreOrderFooter, reviewedLines } from './orderEditor'

describe('销售订单复核', () => {
  it('按订单和明细版本定位同号订单，拒绝旧明细', () => {
    const order = { id: 'a', version: 'line-a' }
    const ours = [{ id: 'line-a', pid: 'a' }]
    expect(reviewedLines(order, [[{ id: 'other', pid: 'b' }], ours])).toEqual(ours)
    expect(() => reviewedLines(order, [[{ id: 'old', pid: 'a' }]])).toThrow()
    expect(() => reviewedLines(order, [[...ours, { id: 'wrong', pid: 'b' }]])).toThrow()
    expect(() => reviewedLines(order, [])).toThrow()
  })
  it('保留交货日、备注、人员、物流单号和已上传附件', () => {
    const footer = orderFooter({ arrivalDate: new Date(2027, 0, 2), remarks: '分两次发货',
      relatedPerson: 'owner', logistics: { key: 'auto', name: '自动识别', number: 'express' },
      documentAttachment: [{ name: '附件', status: 'success', response: { data: { url: '/qa/test' } } }]
    }, '2026-12-31')
    expect(footer).toMatchObject({ arrival: '2027-01-02T00:00:00', pending: false, data: '分两次发货' })
    const form = {}
    restoreOrderFooter(form, footer)
    expect(orderFooter(form,'2026-12-31')).toEqual(footer)
    expect(orderFooter({documentAttachment:[{status:'uploading'}]},'2026-12-31').pending).toBe(true)
  })
  it('先对折扣额四舍五入，按折后金额计税', () => {
    expect(orderAmounts(100,2,10,13)).toEqual({amount:180,taxAmount:23.4,total:203.4})
    expect(orderAmounts(0.0001,1,50,0).total).toBe(0)
  })
})
