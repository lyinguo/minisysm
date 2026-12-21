import { describe, expect, it, vi } from 'vitest'
import { plannedItems } from '../orderCopy'
import { describePlan } from './stockPlan'

vi.mock('@/plugins/http', () => ({ useHttp: vi.fn() }))
const a = {warehouse:'A', name:'甲仓', nums:6}
const b = {warehouse:'B', name:'乙仓', nums:3}
const item = {
  id:'order-line', available:10, goods:'product', name:'商品', number:'p1', unit:'件',
  attr:'red', warehouse:'', price:100, tax:13, discount:10, nums:10,
  plan:{ available:9, picks:[a,b], moves:[], shortage:1 }
}

describe('stock-aware order fulfillment', () => {
  it('preserves order line, prices and attributes while splitting only the ready quantity', () => {
    const sale = plannedItems([item], 'sale')
    expect(sale).toEqual([a,b].map(p => ({...item, warehouse:p.warehouse, available:p.nums, nums:p.nums})))
    expect(plannedItems([item], 'purchase').map(p => p.nums)).toEqual([1])
    expect(plannedItems([item], 'transfer')).toEqual([])
    expect(item.nums).toBe(10)
    expect(describePlan(item.plan,'件')).toContain('甲仓 发 6 件 · 乙仓 发 3 件 · 还缺 1 件')
  })
  it('keeps movements separate when a dispatch point is mandatory', () => {
    const fixed = {...item, warehouse:'A', plan:{...item.plan, picks:[a], moves:[b]}}
    expect(plannedItems([fixed], 'transfer')).toMatchObject([{warehouse:'B', destination:'A', nums:3}])
    expect(plannedItems([fixed], 'sale')).toMatchObject([{warehouse:'A', nums:6}])
    expect(plannedItems([fixed], 'purchase')).toMatchObject([{nums:1}])
  })
  it('skips fulfilled items and blocks unknown inventory instead of purchasing the full order', () => {
    expect(plannedItems([{...item,available:0}], 'purchase')).toEqual([])
    expect(plannedItems([{...item,plan:{...item.plan,shortage:0}}], 'purchase')).toEqual([])
    expect(() => plannedItems([{...item,plan:{...item.plan,warning:'库存异常'}}], 'sale')).toThrow('库存异常')
  })
})
