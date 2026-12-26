import { stringify } from 'qs'
import type { JsonVO } from './http'

// Only selector metadata may be reused. No documents, availability, prices,
// balances, approvals, session checks, or menus are served from this cache.
const sales = '/sale/order/choices'
const directory = '/basic_information/customer/ownership-options'
const arrays = new Set([
  '/j3-purchase/purchase-order/supply/warehouses?booking=true',
  '/j3-purchase/purchase-order/supply/warehouses?booking=false',
  '/basic_information/warehouse/getWarehouseNameList',
  '/goods/category-tree'
])
const reads = new Set([
  '/sale/order/saleOrdersList', '/sale/order/stock-plan',
  '/j3-purchase/purchase-order/supply/eligible', '/j3-purchase/purchase-order/supply/catalog'
])
const lifetime = 20_000
const capacity = 12
const updateKey = 'psi.optionsChanged'
type Entry = { until: number; promise: Promise<JsonVO<unknown>> }
type Pool = { scope: string; entries: Map<string, Entry> }
let pools = new WeakMap<object, Pool>()

export function invalidateOptions() {
  pools = new WeakMap()
}

export function isMutation(method: string, url: string) {
  const verb = method.toLowerCase()
  return !['head', 'get', 'options'].includes(verb) && !(verb === 'post' && reads.has(url.split('?')[0]))
}

export function publishOptionChange() {
  invalidateOptions()
  // Only an invalidation marker crosses tabs. Browser storage can be disabled.
  try { localStorage.setItem(updateKey, Date.now() + '-' + Math.random()) } catch { /* local only */ }
}

export function observeOptions() {
  const onStorage = (event: StorageEvent) => {
    if (!event.key || [updateKey, 'token', 'refreshToken'].includes(event.key)) invalidateOptions()
  }
  const onVisible = () => { if (!document.hidden) invalidateOptions() }
  window.addEventListener('storage', onStorage)
  document.addEventListener('visibilitychange', onVisible)
  return () => {
    window.removeEventListener('storage', onStorage)
    document.removeEventListener('visibilitychange', onVisible)
  }
}

function supported(url: string, data: any) {
  if (url === sales) return !!data?.frame && Array.isArray(data.customers) && Array.isArray(data.warehouses)
  if (url === directory) return Array.isArray(data?.organizations) && Array.isArray(data?.users)
  return Array.isArray(data)
}

export async function readOptions<T>(
  client: object, getScope: () => string, url: string, query: unknown, read: () => Promise<JsonVO<T>>, retried = false
): Promise<JsonVO<T>> {
  if (!arrays.has(url) && url !== sales && url !== directory) return read()
  const scope = getScope()
  if (!scope || typeof structuredClone !== 'function') return read()
  let pool = pools.get(client)
  if (pool?.scope !== scope) {
    pool = { scope, entries: new Map() }
    pools.set(client, pool)
  }
  const entries = pool.entries
  const now = Date.now()
  for (const [key, item] of entries) if (item.until <= now) entries.delete(key)
  const key = url + '\n' + stringify(query)
  let entry = entries.get(key)
  if (!entry) {
    if (entries.size >= capacity) entries.delete(entries.keys().next().value!)
    const pending = { until: now + lifetime, promise: read() }
    entries.set(key, pending)
    entry = pending
  }
  try {
    const result = await entry.promise as JsonVO<T>
    if (scope !== getScope()) throw new Error('登录用户或组织已变更，请重新加载')
    if (pools.get(client) !== pool) {
      // A write or explicit refresh overtook this request. Join the newer read, if one exists.
      if (retried) throw new Error('资料正在更新，请重新加载')
      return readOptions(client, getScope, url, query, read, true)
    }
    if (result.code !== 10000 || !supported(url, result.data)) {
      if (entries.get(key) === entry) entries.delete(key)
      return result
    }
    // A caller may edit its rows. Never share row objects across forms.
    return structuredClone(result)
  } catch (error) {
    if (entries.get(key) === entry) entries.delete(key)
    throw error
  }
}
