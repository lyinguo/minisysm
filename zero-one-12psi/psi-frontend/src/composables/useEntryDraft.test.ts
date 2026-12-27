import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { clearEntryDrafts, entryCache } from './useEntryDraft'

describe('本机新单暂存', () => {
  const value = { rows: [{ product: 'test', quantity: 2 }] }
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    localStorage.setItem('psi.loginInstance', 'first')
  })
  afterEach(() => {
    vi.useRealTimers()
    sessionStorage.clear()
    localStorage.clear()
  })
  it('隔离用户、组织和单据类型，退出时只清除本人暂存', () => {
    entryCache('sale')!.save(value)
    expect(entryCache('purchase')!.read()).toBeUndefined()
    sessionStorage.setItem('psi.tradeFrame', 'other')
    expect(entryCache('sale')!.read()).toBeUndefined()
    sessionStorage.clear()
    localStorage.setItem('psi.loginInstance', 'second')
    expect(entryCache('sale')!.read()).toBeUndefined()
    entryCache('sale')!.save(value)
    clearEntryDrafts('first')
    expect(entryCache('sale')!.read()).toEqual(value)
    localStorage.setItem('psi.loginInstance', 'first')
    expect(entryCache('sale')!.read()).toBeUndefined()
  })
  it('不允许旧窗口覆盖新草稿，提交清空后不能复活', () => {
    const tab = entryCache('booking')!
    const other = entryCache('booking')!
    tab.save(value)
    expect(() => other.save(value)).toThrow('另一窗口')
    const stale = entryCache('booking')!
    tab.save(null)
    expect(() => stale.save(value)).toThrow('另一窗口')
    expect(entryCache('booking')!.read()).toBeUndefined()
  })
  it('过期自动清理，过期登录不能写回', () => {
    vi.useFakeTimers()
    const tab = entryCache('receipt')!
    tab.save(value)
    vi.advanceTimersByTime(86400001)
    expect(tab.read()).toBeUndefined()
    localStorage.removeItem('psi.loginInstance')
    tab.save(value)
    expect(localStorage.length).toBe(0)
  })
})
