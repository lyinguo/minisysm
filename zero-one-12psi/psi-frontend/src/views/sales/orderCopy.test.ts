import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { clearOrderCopy, copyApprovedOrder, takeOrder } from './orderCopy'

const get = vi.hoisted(() => vi.fn())
vi.mock('@/plugins/http', () => ({ useHttp: () => ({ get }) }))
vi.mock('element-plus', () => ({ ElMessage: { error: vi.fn(), warning: vi.fn() } }))

const approved = (id: string) => ({
  code: 10000,
  data: {id, number:id, items:[{
    id:'line', goods:'goods', warehouse:'to', available:2,
    plan:{picks:[{warehouse:'to',nums:1}], moves:[{warehouse:'from',nums:1}], shortage:1}
  }]}
})
async function setup() {
  const paths = ['/sales-booking','/sales-order','/purchase-booking','/transfer-order','/inventory-query']
  const router = createRouter({
    history: createMemoryHistory(),
    routes: paths.map(path => ({path, component:{template:'<div />'}}))
  })
  await router.push('/sales-booking')
  return router
}

afterEach(() => {
  clearOrderCopy()
  vi.restoreAllMocks()
  get.mockReset()
})

describe('approved order handoff', () => {
  it('cannot pull a user back after visiting inventory, even when the same source URL is opened again', async () => {
    const router = await setup()
    let finish!: (result: unknown) => void
    get.mockReturnValueOnce(new Promise(resolve => { finish = resolve }))
    const pending = copyApprovedOrder(router, 'old', 'sale')
    await router.push('/inventory-query')
    await router.push('/sales-booking')
    finish(approved('old'))
    await pending
    expect(router.currentRoute.value.path).toBe('/sales-booking')
    expect(takeOrder('sale', false)).toBeUndefined()
  })

  it('drops a switched order, a mismatched response and a response from the previous session', async () => {
    const router = await setup()
    get.mockResolvedValueOnce(approved('first')).mockResolvedValueOnce(approved('other')).mockResolvedValueOnce(approved('third'))
    await copyApprovedOrder(router, 'first', 'sale', () => false)
    await copyApprovedOrder(router, 'second', 'sale')
    const pending = copyApprovedOrder(router, 'third', 'sale')
    clearOrderCopy()
    await pending
    expect(router.currentRoute.value.path).toBe('/sales-booking')
    expect(takeOrder('sale', false)).toBeUndefined()
  })

  it('discards a handoff on a duplicate navigation even if the current path matches', async () => {
    const router = await setup()
    await router.push('/transfer-order')
    get.mockResolvedValueOnce(approved('same'))
    expect(await copyApprovedOrder(router, 'same', 'transfer')).toBeUndefined()
    expect(takeOrder('transfer', false)).toBeUndefined()
  })

  it('does not discard newer lines when an earlier failure returns', async () => {
    const router = await setup()
    let reject!: (reason: Error) => void
    get.mockReturnValueOnce(new Promise((_resolve, fail) => { reject = fail })).mockResolvedValueOnce(approved('new'))
    const pending = copyApprovedOrder(router, 'old', 'purchase')
    expect(await copyApprovedOrder(router, 'new', 'transfer')).toBe(true)
    reject(Error('stale'))
    await pending
    expect(takeOrder('purchase', false)).toBeUndefined()
    expect(takeOrder('transfer', false)).toMatchObject({
      id:'new', items:[{goods:'goods', destination:'to', warehouse:'from', nums:1}]
    })
    expect(takeOrder('transfer', false)).toBeUndefined()
  })

  it('does not clear the next handoff if the first router push settles late', async () => {
    const router = await setup()
    let reject!: (reason: Error) => void
    const push = vi.spyOn(router, 'push').mockReturnValueOnce(new Promise((_resolve, fail) => { reject = fail }))
    get.mockResolvedValueOnce(approved('old')).mockResolvedValueOnce(approved('new'))
    const previous = copyApprovedOrder(router, 'old', 'sale')
    await Promise.resolve()
    expect(push).toHaveBeenCalledTimes(1)
    await copyApprovedOrder(router, 'new', 'purchase')
    reject(Error('failed'))
    await previous
    expect(takeOrder('purchase', false)?.id).toBe('new')
  })

  it('clears an unconsumed handoff when the session changes', async () => {
    const router = await setup()
    get.mockResolvedValueOnce(approved('old'))
    await copyApprovedOrder(router, 'old', 'sale')
    clearOrderCopy()
    expect(takeOrder('sale', false)).toBeUndefined()
  })
})
