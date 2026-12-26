import { afterEach, describe, expect, it, vi } from 'vitest'
import HttpClient from './http'
import { invalidateOptions, observeOptions, readOptions } from './optionCache'

const choices = '/sale/order/choices'
const supplierWarehouses = '/j3-purchase/purchase-order/supply/warehouses?booking=true'
const value = (id = 'A') => ({code: 10000, message: 'ok', data: { frame: 'main', warehouses: [{id}], customers: [] }})
const session = () => 'one'
afterEach(() => { vi.useRealTimers(); invalidateOptions() })

describe('workspace option reuse', () => {
  it('shares only pending and recent selector reads and isolates editable rows', async () => {
    vi.useFakeTimers()
    const client = {}
    const read = vi.fn(async () => value())
    const load = () => readOptions(client, session, choices, {kind: 'sale'}, read)
    const [a, b] = await Promise.all([load(), load()])
    a.data!.warehouses[0].id = 'other'
    expect(b.data!.warehouses[0].id).toBe('A')
    expect((await load()).data!.warehouses[0].id).toBe('A')
    expect(read).toHaveBeenCalledOnce()
    vi.advanceTimersByTime(20_000)
    await load()
    expect(read).toHaveBeenCalledTimes(2)
  })

  it('separates sale/order, organization, client and login, including responses arriving after logout', async () => {
    let actor = 'one'
    const scope = () => actor
    const a = {}, b = {}
    const read = vi.fn(async () => value())
    const load = (client: object, kind: string, frame = '') => readOptions(client, scope, choices, { kind, frame }, read)
    await load(a, 'sale')
    await load(b, 'sale')
    await load(a, 'order')
    await load(a, 'order', 'second')
    const pending = load(a, 'order', 'third')
    actor = 'two'
    await expect(pending).rejects.toThrow('已变更')
    await load(a, 'sale')
    expect(read).toHaveBeenCalledTimes(6)
  })

  it('never reuses an error, partial reply or denied request', async () => {
    const client = {}
    const read = vi.fn().mockRejectedValueOnce(new Error('network')).mockResolvedValueOnce({code:403})
      .mockResolvedValueOnce({code:10000, data:{frame:'a'}}).mockResolvedValue(value())
    const get = () => readOptions(client, session, choices, {}, read)
    await expect(get()).rejects.toThrow('network')
    await get(); await get(); await get(); await get()
    expect(read).toHaveBeenCalledTimes(4)
  })

  it('reads again across writes and prevents an earlier pending response from restoring stale options', async () => {
    let complete!: (r: ReturnType<typeof value>) => void
    const slow = new Promise<ReturnType<typeof value>>(resolve => { complete = resolve })
    const read = vi.fn().mockReturnValueOnce(slow).mockResolvedValue(value('new'))
    const client = {}
    const old = readOptions(client, session, choices, {}, read)
    invalidateOptions()
    await readOptions(client, session, choices, {}, read)
    complete(value('old'))
    expect(await old).toEqual(value('new'))
    expect(read).toHaveBeenCalledTimes(2)
  })

  it('keeps live documents and stock out of the cache and invalidates on a write or cross-tab change', async () => {
    const stop = observeOptions()
    const http = new HttpClient({}, undefined, session)
    const request = vi.spyOn(http.getInstance(), 'request').mockResolvedValue({data: {code:10000, data:[]}})
    try {
      await http.get(supplierWarehouses)
      await http.get(supplierWarehouses)
      expect(request).toHaveBeenCalledOnce()
      await http.post('/basic_information/warehouse/update', {})
      await http.get(supplierWarehouses)
      expect(request).toHaveBeenCalledTimes(3)
      window.dispatchEvent(new StorageEvent('storage', { key: 'psi.optionsChanged' }))
      await http.get(supplierWarehouses)
      expect(request).toHaveBeenCalledTimes(4)
      for (const url of ['/j2-store/inventory/query/list/select','/payment-order/documents','/login/get-menus','/sale/form/list']) {
        await http.get(url)
        await http.get(url)
      }
      expect(request).toHaveBeenCalledTimes(12)
    } finally { stop() }
  })
})
