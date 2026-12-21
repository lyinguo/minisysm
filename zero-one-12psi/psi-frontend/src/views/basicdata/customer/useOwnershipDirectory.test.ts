import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { useOwnershipDirectory } from './useOwnershipDirectory'

const http = vi.hoisted(() => ({ get: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => http }))

const options = {
  code: 10000,
  data: {
    currentUserId: 'sales',
    organizations: [{ id: 'north', name: '北区' }],
    users: [{ id: 'sales', login: 'sales', frame: 'north', name: '跟进人' }]
  }
}

function render() {
  let state!: ReturnType<typeof useOwnershipDirectory>
  const wrapper = mount({
    setup() {
      state = useOwnershipDirectory()
      return () => null
    }
  })
  return { state, wrapper }
}

describe('组织和用户加载', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    http.get.mockReset()
  })
  afterEach(() => vi.useRealTimers())

  it('首次渲染显示加载中，超时只重试归属查询，恢复后使用实际账号', async () => {
    http.get.mockRejectedValueOnce({ originalError: { code: 'ECONNABORTED' } }).mockResolvedValueOnce(options)
    const { state, wrapper } = render()
    try {
      expect(state.loadingDirectory.value).toBe(true)
      await state.loadDirectory()
      expect(state.directoryError.value).toBe('')
      expect(state.loadingDirectory.value).toBe(true)
      await vi.advanceTimersByTimeAsync(1000)
      expect(http.get.mock.calls.map(([url]) => url)).toEqual(Array(2).fill('/basic_information/customer/ownership-options'))
      expect(state.directory.value?.matches('north', 'sales')).toBe(true)
      expect(state.loadingDirectory.value).toBe(false)
    } finally { wrapper.unmount() }
  })

  it('连续失败限制重试次数，网络恢复后重新核实', async () => {
    http.get.mockRejectedValue({ status: 503 })
    const { state, wrapper } = render()
    try {
      await state.loadDirectory()
      await vi.advanceTimersByTimeAsync(10000)
      expect(http.get).toHaveBeenCalledTimes(2)
      expect(state.directoryError.value).toContain('稍后重新加载')
      expect(state.loadingDirectory.value).toBe(false)
      http.get.mockResolvedValueOnce(options)
      window.dispatchEvent(new Event('online'))
      await vi.advanceTimersByTimeAsync(0)
      expect(state.directory.value?.me?.id).toBe('sales')
      expect(state.directoryError.value).toBe('')
    } finally { wrapper.unmount() }
  })

  it.each([
    [{ code: 403 }, '无权查看'],
    [{ code: 401 }, '重新登录'],
    [{ code: 10000, data: { organizations: [] } }, '不完整']
  ])('拒绝或数据不完整时不重试、不沿用旧归属 %j', async (body, reason) => {
    http.get.mockResolvedValueOnce(options).mockResolvedValueOnce(body)
    const { state, wrapper } = render()
    try {
      await state.loadDirectory()
      expect(state.directory.value).not.toBeNull()
      await state.loadDirectory()
      window.dispatchEvent(new Event('online'))
      await vi.advanceTimersByTimeAsync(2000)
      expect(http.get).toHaveBeenCalledTimes(2)
      expect(state.directory.value).toBeNull()
      expect(state.directoryError.value).toContain(reason)
    } finally { wrapper.unmount() }
  })

  it('新请求优先，页面销毁后取消未执行的重试', async () => {
    let rejectOld!: (error: Error) => void
    http.get.mockImplementationOnce(() => new Promise((_, reject) => { rejectOld = reject }))
      .mockResolvedValueOnce(options).mockRejectedValueOnce({ originalError: { code: 'ERR_NETWORK' } })
    const { state, wrapper } = render()
    try {
      const old = state.loadDirectory()
      await state.loadDirectory()
      rejectOld(new Error('expired'))
      await old
      expect(state.directory.value?.me?.id).toBe('sales')
      await state.loadDirectory()
    } finally { wrapper.unmount() }
    await vi.advanceTimersByTimeAsync(2000)
    expect(http.get).toHaveBeenCalledTimes(3)
  })
})
