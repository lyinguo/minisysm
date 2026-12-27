import { afterEach, expect, it, vi } from 'vitest'
import { effectScope } from 'vue'
import { AxiosHeaders } from 'axios'
import { serviceBusyError } from '@/apis/serviceBusy'
import { useReviewThrottle } from './useReviewThrottle'

afterEach(() => { vi.useRealTimers() })
const busy = (status: number) => serviceBusyError({
  status, statusText: 'Busy', headers: { 'retry-after': '3' },
  config: { headers: new AxiosHeaders(), method: 'post' }, data: {}
})

it('限流保留原操作，按服务器时间解锁，换单和销毁时清除计时器', async () => {
  vi.useFakeTimers()
  const scope = effectScope()
  const gate = scope.run(useReviewThrottle)!
  const rejection = await busy(429)
  expect(gate.rejected(rejection, '审核')).toBe(true)
  vi.advanceTimersByTime(2000)
  expect(gate.waiting.value).toBe(true)
  expect(gate.notice.value).toContain('1 秒后')
  vi.advanceTimersByTime(1000)
  expect(gate.waiting.value).toBe(false)
  expect(gate.notice.value).toContain('再次点击“审核”')
  gate.reset()
  expect(gate.notice.value).toBe('')
  gate.rejected(rejection, '核对')
  scope.stop()
  expect(vi.getTimerCount()).toBe(0)
})

it('服务故障和网络超时不能当作未受理', async () => {
  const scope = effectScope()
  const gate = scope.run(useReviewThrottle)!
  expect(gate.rejected(await busy(503), '审核')).toBe(false)
  expect(gate.rejected(new Error('timeout'), '核对')).toBe(false)
  expect(gate.notice.value).toBe('')
  scope.stop()
})
