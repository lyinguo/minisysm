import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useUserStore } from './user'
import { logout } from '@/apis/login'

const { get, post } = vi.hoisted(() => ({get: vi.fn(), post: vi.fn()}))
vi.mock('@/plugins/http', () => ({ useHttp: () => ({ get, post }), DataUpType: {} }))
vi.mock('@/apis/login', () => ({ logout: vi.fn() }))

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  sessionStorage.clear()
  setActivePinia(createPinia())
})
const current = { code: 10000, data: { id: 'actor', username: 'member' } }
function login() {
  const store = useUserStore()
  store.setToken({token:'a.b.c', refreshToken:'d.e.f', tokenHead:'Bearer'})
  return store
}

describe('login-scoped workspace', () => {
  it('detaches old tabs without erasing another login or rehydrating its token', async () => {
    const first = login()
    first.user = current.data as any
    first.setLoaded(true)
    const second = useUserStore(createPinia())
    second.setToken({token: 'another.session.token', tokenHead:'Bearer', refreshToken:'another.refresh.token'})
    expect(first.syncSharedSession()).toBe(true)
    expect(first.sessionEnded).toBe(true)
    expect(first.isLoaded).toBe(false)
    expect(first.user).toBeNull()
    first.loadToken()
    expect(first.getToken).toBeNull()
    expect(localStorage.getItem('token')).toBe(second.getToken)
    expect(localStorage.getItem('refreshToken')).toBe(second.refreshToken)
  })

  it('shares renewal within one login without removing loaded data and detaches after logout', () => {
    const first = login()
    const second = useUserStore(createPinia())
    second.loadToken()
    second.setLoaded(true)
    first.setToken({token:'renewed.session.token', refreshToken:'renewed.refresh.token', tokenHead:'Bearer'}, true)
    expect(second.syncSharedSession()).toBe(false)
    expect(second.getToken).toBe('renewed.session.token')
    expect(second.refreshToken).toBe('renewed.refresh.token')
    expect(second.isLoaded).toBe(true)
    first.clearSession()
    expect(second.syncSharedSession()).toBe(true)
    expect(second.getToken).toBeNull()
  })

  it('does not clear a later login when an earlier logout request finishes', async () => {
    const store = login()
    let complete!: () => void
    vi.mocked(logout).mockImplementationOnce(() => new Promise<void>(resolve => { complete = resolve }))
    const pending = store.resetSaveData()
    store.setToken({token:'new.session.token', refreshToken:'new.refresh.token', tokenHead:'Bearer'})
    complete()
    expect(await pending).toBe(false)
    expect(store.getToken).toBe('new.session.token')
    expect(localStorage.getItem('token')).toBe('new.session.token')
  })
  it('loads identity and authorised menus only once for overlapping navigations', async () => {
    const store = login()
    get.mockResolvedValueOnce(current).mockResolvedValueOnce({code:10000,
      data:[{id:1,name:'首页',children:[{id:2,name:'库存查询',resource:'/room/stock'}]}]})
    await Promise.all([store.ensureSession(),store.ensureSession()])
    await store.ensureSession()
    expect(get.mock.calls.map(([url]) => url)).toEqual(['/login/current-user','/login/get-menus'])
    expect(store.menus).toMatchObject([{id:'2', href:'/inventory-query'}])
    expect(store.isLoaded).toBe(true)
  })

  it('discards late session details and prevents token renewal after logout', async () => {
    const store = login()
    get.mockResolvedValueOnce(current)
    post.mockResolvedValueOnce({code:10000, data:{token:'late'}})
    const pending = store.ensureSession()
    const renewal = store.reloadToken()
    store.clearSession()
    await expect(pending).rejects.toThrow('已变化')
    await expect(renewal).rejects.toThrow('已变化')
    expect(store.getToken).toBeNull()
    expect(store.user).toBeNull()
    expect(store.menus).toHaveLength(0)
  })

  it('allows retry after failure and never loads the ordinary menus for a follow-up user', async () => {
    const store = login()
    get.mockRejectedValueOnce(new Error('network')).mockResolvedValueOnce({
      code:10000, data:{...current.data,roles:['ROLE_PSI_FOLLOWUP']}
    })
    await expect(store.ensureSession()).rejects.toThrow('network')
    await store.ensureSession()
    expect(get).toHaveBeenCalledTimes(2)
    expect(store.followupOnly).toBe(true)
    expect(store.menus).toHaveLength(0)
  })
})
