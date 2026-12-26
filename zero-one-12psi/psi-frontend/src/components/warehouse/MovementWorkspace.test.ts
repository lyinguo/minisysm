import { describe, it, beforeEach, afterEach, expect, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ElementPlus, { ElSelectV2, ElMessageBox } from 'element-plus'
import MovementWorkspace from './MovementWorkspace.vue'
import * as orderCopy from '@/views/sales/orderCopy'
import { validateMovement } from './movementValidation'

const http = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => http }))
vi.mock('@/components/operationpoptable/OperationPopTable.vue', () => ({default:{
  name:'TestPicker', emits:['confirm'], template:'<div />'
}}))

const result = (data: unknown) => ({code:10000,data})
const product = {id:'g', name:'商品甲', unit:'个', buy:10}
const line = {id:'l', goods:'g', nums:1, price:10, warehouse:'a', storehouse:'b'}
const header = {id:'d', number:'A123', time:'2026-11-15 11:00:00', examine:0}
let posted = false
let detailFailure = false
beforeEach(() => {
  detailFailure = posted = false
  vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
  http.get.mockImplementation(async (url:string) => {
    if (url.endsWith('/options')) return result({warehouses:[{id:'a',name:'东仓'},{id:'b',name:'西仓'}]})
    if (url.endsWith('/other') || (detailFailure && url.endsWith('/d'))) throw Error('读取失败')
    if (url.endsWith('/d')) return result({
      header:{...header,examine:Number(posted)},items:[line],goods:[product],version:'V1'
    })
    return result({rows:[header,{id:'other',number:'B456',examine:0}],total:2})
  })
  http.post.mockImplementation(async (url:string) => {
    if (url.endsWith('/audit')) posted = true
    return result('d')
  })
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.clearAllMocks()
  document.body.innerHTML=''
})

async function setup() {
  const router = createRouter({history:createMemoryHistory(),routes:[{path:'/transfer-order',component:{template:'<div />'}}]})
  await router.push('/transfer-order')
  const wrapper = mount(MovementWorkspace, {
    props:{kind:'transfer'}, attachTo:document.body, global:{plugins:[ElementPlus,router]}
  })
  await flushPromises()
  async function click(text:string) {
    await wrapper.findAll('button').find(b=>b.text()===text)!.trigger('click')
    await flushPromises()
  }
  async function choose() {
    await click('选择商品')
    wrapper.getComponent({name:'TestPicker'}).vm.$emit('confirm',[product])
    await flushPromises()
  }
  return {wrapper,router,click,choose}
}

describe('调拨与盘点', () => {
  it('claims a transfer before loading options and ignores the old load after leaving', async () => {
    const take = vi.spyOn(orderCopy, 'takeOrder')
    let release!: (result: unknown) => void
    http.get.mockReturnValueOnce(new Promise(resolve => { release = resolve }))
    const { wrapper, router } = await setup()
    try {
      expect(take).toHaveBeenCalledExactlyOnceWith('transfer', false)
      router.addRoute({path:'/inventory-query',component:{template:'<div />'}})
      await router.push('/inventory-query')
      release(result({warehouses:[]}))
      await flushPromises()
      expect(take).toHaveBeenCalledTimes(1)
      expect(http.get).toHaveBeenCalledTimes(1)
    } finally { wrapper.unmount() }
  })

  it('guides the user from product choice through warehouse validation to posting',async () => {
    const {wrapper,click,choose} = await setup()
    try {
      expect(wrapper.find('table').exists()).toBe(false)
      expect(wrapper.text()).not.toContain('保存草稿')
      await choose()
      await click('保存草稿')
      expect(wrapper.findAll('.invalid')).toHaveLength(2)
      expect(wrapper.get('.invalid').element.contains(document.activeElement)).toBe(true)
      const [source,target]=wrapper.findAllComponents(ElSelectV2)
      source.vm.$emit('update:modelValue','a')
      target.vm.$emit('update:modelValue','a')
      await click('保存草稿')
      expect(wrapper.text()).toContain('调入仓库不能与调出仓库相同')
      expect(http.post).not.toHaveBeenCalled()
      target.vm.$emit('update:modelValue','b')
      await flushPromises()
      expect(wrapper.find('.invalid').exists()).toBe(false)
      await click('保存草稿')
      expect(wrapper.text()).toContain('草稿 · 库存未变')
      await click('审核调拨')
      expect(wrapper.text()).toContain('已审核 · 库存已更新')
      expect(wrapper.text()).not.toContain('删除草稿')
      expect(wrapper.text()).not.toContain('选择商品')
      expect(http.post).toHaveBeenCalledTimes(2)
    } finally { wrapper.unmount() }
  })
  it('never pairs an old detail with an id whose fetch failed',async () => {
    const {wrapper,router,click} = await setup()
    try {
      await wrapper.findAll('.document')[0].trigger('click')
      await flushPromises()
      await wrapper.findAll('.document')[1].trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.query.id).toBe('d')
      expect(wrapper.text()).toContain('读取失败')
      await click('审核调拨')
      expect(http.post).toHaveBeenCalledWith('/j2-store/transfer/documents/audit',expect.objectContaining({ids:['d']}))
    } finally { wrapper.unmount() }
  })
  it('recovers a saved draft with GET only when the detail request previously failed',async () => {
    const {wrapper,click,choose} = await setup()
    try {
      await choose()
      wrapper.findAllComponents(ElSelectV2).forEach((select,i)=>select.vm.$emit('update:modelValue',i ? 'b' : 'a'))
      detailFailure=true
      await click('保存草稿')
      expect(wrapper.text()).not.toContain('保存草稿')
      detailFailure=false
      await click('重新加载单据')
      expect(wrapper.text()).toContain('审核调拨')
      expect(http.post).toHaveBeenCalledTimes(1)
    } finally { wrapper.unmount() }
  })
  it('distinguishes blank and zero counts, validates batches, serials and duplicate lines', () => {
    expect(validateMovement([{...line,counted:0}],true)).toEqual([{}])
    expect(validateMovement([{...line,counted:''}],true)[0].quantity).toBeTruthy()
    expect(validateMovement([{...line,nums:0}],false)[0].quantity).toBeTruthy()
    const row={...line,counted:1,batchEnabled:true,serialEnabled:true}
    expect(Object.keys(validateMovement([row],true)[0])).toEqual(['batch','mfd','serial'])
    const valid={...row,batch:'B1',mfd:'2026-11-14',serialText:'ONE'}
    expect(validateMovement([valid,valid],true)[1]).toMatchObject({warehouse:expect.any(String),serial:expect.any(String)})
  })
})
