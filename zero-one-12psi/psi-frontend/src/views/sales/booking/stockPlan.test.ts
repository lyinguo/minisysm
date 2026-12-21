import { describe, expect, it, vi } from 'vitest'
import { plannedItems } from '../orderCopy'
import { availability, describePlan, previewBatches, stockReason } from './stockPlan'

vi.mock('@/plugins/http', () => ({ useHttp: vi.fn() }))
const a = {warehouse:'A', name:'甲仓', nums:6}
const b = {warehouse:'B', name:'乙仓', nums:3}
const item = {
  id:'order-line', available:10, goods:'product', name:'商品', number:'p1', unit:'件',
  attr:'red', warehouse:'', price:100, tax:13, discount:10, nums:10,
  plan:{ available:9, picks:[a,b], moves:[], shortage:1 }
}

describe('stock-aware order fulfillment', () => {
  it('separates requested quantity, zero, loading, errors and non-stock services', () => {
    const empty = {available:0, picks:[], moves:[], shortage:1}
    expect(availability(undefined,'件')).toBe('待查询')
    expect(availability(empty,'件')).toBe('0 件')
    expect(availability({...empty,warning:'异常'},'件')).toBe('需核对')
    expect(availability({...empty,service:true},'件')).toBe('服务商品')
    expect(describePlan({...empty,shortageReason:'RESERVED'},'件')).toBe('已被待出库单占用 · 还缺 1 件')
    expect(stockReason({...empty,shortageReason:'IN_ORDER'})).toContain('本单')
    expect(stockReason({...empty,shortageReason:'OTHER_ORG'})).toContain('其他组织')
    expect(stockReason({...empty,shortageReason:'MISSING_WAREHOUSE'})).toContain('有效仓库')
    expect(stockReason({...empty,moves:[a]})).toContain('调入')
  })
  it('counts prior lines once per candidate and splits large previews without splitting a SKU', () => {
    const row = {goodsId:'a',attr:'',unit:'件',quantity:1,warehouse:''}
    const other = {...row,goodsId:'b'}
    const batches = previewBatches([other,row], Array(199).fill(row))
    expect(batches.map(b=>b.indices)).toEqual([[0],[199]])
    expect(batches.map(b=>b.rows.length)).toEqual([1,200])
    expect(previewBatches([row,other],[other])).toEqual([{rows:[row,other,other],indices:[0,2]}])
  })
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
