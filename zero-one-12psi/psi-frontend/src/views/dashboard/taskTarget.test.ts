import { describe, expect, it } from 'vitest'
import { source, taskAction } from './taskTarget'

describe('工作台待跟进', () => {
  const task = { kind: 'bor', id: '71', code: 'CODE', stage: '待审核' }
  const paths = new Set(['/purchase-booking-report', '/sales-booking', '/sales-order-report', '/purchase-order-report'])

  it.each([
    ['bor', '待送审', '去送审', '/purchase-booking-report', 'order'],
    ['bor', '待审核', '去审核', '/purchase-booking-report', 'order'],
    ['bor', '部分收货', '继续收货', '/purchase-booking-report', 'order'],
    ['sor', '待发货', '去发货', '/sales-booking', 'orderId'],
    ['sor', '部分发货', '继续发货', '/sales-booking', 'orderId'],
    ['buy', '待付款', '去付款', '/purchase-order-report', 'receipt'],
    ['sell', '待收款', '去收款', '/sales-order-report', 'sale']
  ])('%s %s 先打开原单', (kind, stage, label, path, key) => {
    const action = taskAction({ ...task, kind, stage }, true, paths)
    expect(action).toMatchObject({ label, target: { path, query: { [key]: '71' } } })
  })

  it.each([
    ['entry','/other-inbound'], ['extry','/other-outbound'],
    ['swap','/transfer-order'], ['count','/inventory-check']
  ])('%s 按任务 ID 打开仓库单据并检查菜单', (kind,path) => {
    const row = {...task, kind, stage: kind === 'count' ? '待盘点' : '待审核'}
    expect(taskAction(row,true,new Set([path]))).toEqual({
      label: kind === 'count' ? '去盘点' : '去审核', target: {path, query:{id:'71'}}
    })
    expect(taskAction(row, true, paths).target.path).toBe('/work-tasks')
    expect(taskAction(row, false, new Set([path])).target.path).toBe('/work-tasks')
  })

  it('同号单据按各自的 ID 定位', () => {
    const bill = { ...task, kind: 'sell' }
    expect(source(bill)?.query).toEqual({ number: 'CODE', sale: '71' })
    expect(source({ ...bill, id: '72' })?.query).toEqual({ number: 'CODE', sale: '72' })
  })

  it('未授权、无对应菜单或无法定位原单时只查任务', () => {
    const fallback = { label: '查看任务', target: { path: '/work-tasks', query: {
      state: 'open', kind: 'bor', keyword: 'CODE'
    } } }
    expect(taskAction(task, false, paths)).toEqual(fallback)
    expect(taskAction(task, true, new Set())).toEqual(fallback)
    expect(taskAction({ ...task, id: '' }, true, paths)).toEqual(fallback)
    expect(taskAction({ ...task, kind: 'other' }, true, paths).target.path).toBe('/work-tasks')
  })
})
