import { beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => ({
  interceptors: {} as any,
  store: {
    getToken: 'old-token' as string | null,
    sessionVersion: 0,
    reloadToken: vi.fn(),
    syncSharedSession: vi.fn(),
    clearSession: vi.fn()
  },
  replace: vi.fn(),
  warning: vi.fn(),
  error: vi.fn(),
  retry: vi.fn()
}))

vi.mock('@/stores/user', () => ({ useUserStore: () => mocks.store }))
vi.mock('element-plus', () => ({ ElMessage: { warning: mocks.warning, error: mocks.error } }))
vi.mock('@/apis/http', () => ({
  default: class {
    constructor(_: unknown, interceptors: unknown) { mocks.interceptors = interceptors }
    getInstance() { return { request: mocks.retry } }
  },
  closeLoading: vi.fn(), showLoading: vi.fn(), DataUpType: {}
}))

import plugin, { pendingReads } from './http'
import { showLoading, closeLoading } from '@/apis/http'

describe('expired login handling', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    mocks.store.getToken = 'old-token'
    mocks.store.sessionVersion = 1
    mocks.store.syncSharedSession.mockReturnValue(false)
    mocks.store.clearSession.mockImplementation(() => { mocks.store.getToken = null })
    mocks.replace.mockImplementation(() => {
      expect(mocks.store.getToken).toBeNull()
      return Promise.resolve()
    })
    plugin.install({ provide: vi.fn(), onUnmount: (dispose: () => void) => dispose() } as any, { router: { replace: mocks.replace } as any })
  })

  it('keeps navigation available for reads and closes only the originating write mask', async () => {
    const { requestInterceptor, responseInterceptor } = mocks.interceptors
    const read = requestInterceptor({ method: 'get', showLoading: true, headers: {} })
    expect(pendingReads.value).toBe(1)
    expect(showLoading).not.toHaveBeenCalled()
    const write = requestInterceptor({ method: 'post', showLoading: true, headers: {} })
    expect(showLoading).toHaveBeenCalledOnce()
    await responseInterceptor({ config: read, data: { code: 10000 } })
    expect(pendingReads.value).toBe(0)
    expect(closeLoading).not.toHaveBeenCalled()
    await responseInterceptor({ config: write, data: { code: 10000 } })
    expect(closeLoading).toHaveBeenCalledOnce()
  })

  it.each([429, 503])('preserves a rejected write and its message on HTTP %i', async status => {
    const { requestInterceptor, responseErrorInterceptor } = mocks.interceptors
    const config = requestInterceptor({ method: 'post', url: '/purchase-note/check', showLoading: true, headers: {} })
    const message = '请先核对采购单状态，避免重复审核'
    const response = { status, config, data: { code: status, message } }
    await expect(responseErrorInterceptor({ config, response })).rejects.toMatchObject({ status, message, config, response })
    expect(closeLoading).toHaveBeenCalledOnce()
    expect(mocks.retry).not.toHaveBeenCalled()
    expect(mocks.store.reloadToken).not.toHaveBeenCalled()
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
    expect(mocks.warning).not.toHaveBeenCalled()
    expect(mocks.error).not.toHaveBeenCalled()
  })

  it('reads an export rejection as JSON and includes the gateway delay once', async () => {
    const { requestInterceptor, responseErrorInterceptor } = mocks.interceptors
    const config = requestInterceptor({ method: 'get', responseType: 'blob', url: '/report/export', headers: {}, showLoading: true })
    const data = Object.assign(new Blob([], { type: 'application/json' }), {
      text: async () => JSON.stringify({ code: 429, message: '导出过于频繁，请稍后重试' })
    })
    const response = { config, status: 429, data, headers: { 'retry-after': '5' } }
    await expect(responseErrorInterceptor({ config, response })).rejects.toMatchObject({
      status: 429, message: '导出过于频繁，请在 5 秒后重试', responseData: { code: 429 }
    })
    expect(pendingReads.value).toBe(0)
    expect(mocks.retry).not.toHaveBeenCalled()
  })

  it('keeps the session and does not replay waiting writes if renewal is temporarily unavailable', async () => {
    const { requestInterceptor, responseErrorInterceptor } = mocks.interceptors
    const config = requestInterceptor({ method: 'post', url: '/login/refresh-token', headers: {} })
    const response = { status: 503, headers: { 'retry-after': '3' }, config }
    mocks.store.reloadToken.mockImplementationOnce(() => responseErrorInterceptor({ config, response }))
    const original = requestInterceptor({ method: 'post', url: '/payment-order/audit', headers: {} })
    await expect(responseErrorInterceptor({ config: original, response: { status: 401 } }))
      .rejects.toThrow('服务暂不可用，请在 3 秒后重试')
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
    expect(mocks.replace).not.toHaveBeenCalled()
    expect(mocks.retry).not.toHaveBeenCalled()
  })

  it('handles missing or malformed busy responses without inventing a wait time', async () => {
    const { responseErrorInterceptor } = mocks.interceptors
    const config = { method: 'post', url: '/sale/order/draft' }
    const response = { status: 503, config, headers: { 'retry-after': 'later' }, data: '<h1>503</h1>' }
    await expect(responseErrorInterceptor({ config, response })).rejects.toThrow('请先核对操作结果')
    await expect(responseErrorInterceptor({ config, response: { ...response, status: 429 } }))
      .rejects.toThrow('操作过于频繁，请稍后重试')
  })

  it('clears credentials before redirecting when refresh returns a business failure', async () => {
    await expect(mocks.interceptors.responseInterceptor({
      config: { url: '/login/refresh-token' },
      data: { code: 9999, data: 'Invalid refresh token (expired)' }
    })).rejects.toThrow('登录已过期')
    expect(mocks.store.clearSession).toHaveBeenCalledOnce()
    expect(mocks.replace).toHaveBeenCalledWith('/login')
    expect(mocks.store.reloadToken).not.toHaveBeenCalled()
  })

  it('handles HTTP refresh rejection without recursively refreshing', async () => {
    await expect(mocks.interceptors.responseErrorInterceptor({
      config: { url: '/login/refresh-token' }, response: { status: 400 }
    })).rejects.toThrow('登录已过期')
    expect(mocks.replace).toHaveBeenCalledOnce()
    expect(mocks.store.reloadToken).not.toHaveBeenCalled()
  })

  it('redirects when automatic refresh fails', async () => {
    mocks.store.reloadToken.mockRejectedValueOnce(new Error('expired'))
    await expect(mocks.interceptors.responseInterceptor({
      config: { url: '/user' }, data: { code: 401, data: 'Jwt expired at yesterday' }
    })).rejects.toThrow('登录已过期')
    expect(mocks.replace).toHaveBeenCalledWith('/login')
  })

  it('shares one refresh and retries each original request', async () => {
    let resolveRefresh!: () => void
    mocks.store.reloadToken.mockReturnValueOnce(new Promise<void>(resolve => { resolveRefresh = resolve }))
    mocks.retry.mockResolvedValue({ data: { code: 10000 } })
    const response = () => ({ config: { url: '/user' }, data: { code: 401, data: 'Jwt expired at yesterday' } })
    const requests = [mocks.interceptors.responseInterceptor(response()), mocks.interceptors.responseInterceptor(response())]
    resolveRefresh()
    await Promise.all(requests)
    expect(mocks.store.reloadToken).toHaveBeenCalledOnce()
    expect(mocks.retry).toHaveBeenCalledTimes(2)
    expect(mocks.replace).not.toHaveBeenCalled()
  })

  it('does not refresh a retried request again', async () => {
    await expect(mocks.interceptors.responseInterceptor({
      config: { url: '/user', _authRetried: true }, data: { code: 401, data: 'Jwt expired at yesterday' }
    })).rejects.toThrow('登录已过期')
    expect(mocks.store.reloadToken).not.toHaveBeenCalled()
    expect(mocks.replace).toHaveBeenCalledOnce()
  })

  it('blocks the first write after a login change even before the storage event arrives', async () => {
    mocks.store.syncSharedSession.mockImplementationOnce(() => {
      mocks.store.getToken = null
      mocks.store.sessionVersion++
      return true
    })
    expect(() => mocks.interceptors.requestInterceptor({
      method: 'post', url: '/purchase-note/check', headers: {}
    })).toThrow('会话已切换')
    await Promise.resolve()
    expect(mocks.replace).toHaveBeenCalledWith('/login')
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
  })

  it('ignores an outdated refresh rejection after another tab renews the same login', async () => {
    mocks.store.getToken = 'new-token'
    const config = {url:'/login/refresh-token', headers:{Authorization:'Bearer old-token'}}
    await expect(mocks.interceptors.responseErrorInterceptor({ config, response:{status:401} })).rejects.toThrow('会话已切换')
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
  })

  it('replays an old read once after a concurrent renewal even if the 401 has no JWT detail', async () => {
    const config = mocks.interceptors.requestInterceptor({ method: 'get', url: '/user', headers: {} })
    mocks.store.getToken = 'renewed'
    mocks.retry.mockResolvedValueOnce({ data: { code: 10000 } })
    await expect(mocks.interceptors.responseInterceptor({ config, data: { code: 401 } }))
      .resolves.toEqual({ data: { code: 10000 } })
    expect(mocks.retry).toHaveBeenCalledOnce()
    expect(mocks.store.reloadToken).not.toHaveBeenCalled()
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
  })

  it('never replays a write on an ambiguous stale 401', async () => {
    const config = mocks.interceptors.requestInterceptor({ method: 'post', url: '/purchase-note/check', headers: {} })
    mocks.store.getToken = 'renewed'
    await expect(mocks.interceptors.responseInterceptor({ config, data: { code: 401 } }))
      .rejects.toThrow('核对操作结果')
    expect(mocks.retry).not.toHaveBeenCalled()
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
  })

  it('rejects an old retry after a second renewal without ending the new session', async () => {
    const config = mocks.interceptors.requestInterceptor({ method: 'get', headers: {}, _authRetried: true })
    mocks.store.getToken = 'renewed'
    await expect(mocks.interceptors.responseErrorInterceptor({ config, response: { status: 401 } }))
      .rejects.toThrow('会话已切换')
    expect(mocks.retry).not.toHaveBeenCalled()
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
  })

  it('still expires the current credential on a generic 401', async () => {
    const config = mocks.interceptors.requestInterceptor({ method: 'get', headers: {} })
    await expect(mocks.interceptors.responseInterceptor({ config, data: { code: 401 } }))
      .rejects.toThrow('登录已过期')
    expect(mocks.retry).not.toHaveBeenCalled()
    expect(mocks.store.clearSession).toHaveBeenCalledOnce()
  })

  it('ignores a late 401 from another login without retrying as the new user', async () => {
    const config = mocks.interceptors.requestInterceptor({ method:'post', url:'/purchase-note/check', headers:{} })
    mocks.store.sessionVersion++
    mocks.store.getToken = 'different'
    await expect(mocks.interceptors.responseErrorInterceptor({ config, response:{status:401} })).rejects.toThrow('会话已切换')
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
    expect(mocks.retry).not.toHaveBeenCalled()
  })

  it('does not log out after a successful refresh when the retried request has a business error', async () => {
    mocks.store.reloadToken.mockResolvedValueOnce(undefined)
    mocks.retry.mockRejectedValueOnce(new Error('单据状态已变化'))
    await expect(mocks.interceptors.responseErrorInterceptor({
      config:{ url:'/purchase-note/check' }, response:{status:401}
    })).rejects.toThrow('单据状态已变化')
    expect(mocks.store.clearSession).not.toHaveBeenCalled()
    expect(mocks.replace).not.toHaveBeenCalled()
  })
})
