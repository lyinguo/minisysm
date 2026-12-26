import {beforeEach,describe,expect,it,vi} from 'vitest'
import {flushPromises,mount} from '@vue/test-utils'
import {createPinia} from 'pinia'
import {createRouter,createMemoryHistory} from 'vue-router'
import ElementPlus, { ElSelectV2 } from 'element-plus'
const api=vi.hoisted(()=>({supplyCatalog:vi.fn(),linkSuppliers:vi.fn(),split:vi.fn()}))
vi.mock('@/apis/purchase/PurchaseBooking/order',()=>({PurchaseOrderAPI:api}))
vi.mock('@/apis/common/api',()=>({CommonAPI:{getWarehouseNameList:vi.fn().mockResolvedValue([
  {id:'warehouse-uuid',name:'实际仓库'}, {id:'west',name:'西仓'}, {id:'east',name:'东仓'}
])}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue',()=>({default:{name:'ProductPicker',emits:['confirm'],template:'<div />'}}))
vi.mock('@/components/ReIcon/src/hooks',()=>({useRenderIcon:()=> 'span'}))
vi.mock('@/apis/basicdata/supplier',()=>({SupplierAPI:{getSupplierList:vi.fn().mockResolvedValue({code:10000,data:{rows:[],total:0}})}}))
import PurchaseBook from './PurchaseBook.vue'
import HomeView from '@/views/HomeView.vue'
import {usePurchaseStore} from '@/stores/purchase'
function seed(pinia:ReturnType<typeof createPinia>){usePurchaseStore(pinia).savePurchaseBookData({headerForm:{supplier:'旧表头不得自动回填',supplierId:'old-header',documentDate:'2026-11-15',arrivalDate:'2026-11-16',documentNumber:'QA-SPLIT'},isAudited:false,tableData:[{productName:'商品甲',goodsId:'goods-a',supplierId:'supplier-a',warehouseId:'warehouse-uuid',unit:'件',price:100,quantity:2,taxRate:13},{productName:'商品乙',goodsId:'goods-b',supplierId:'supplier-b',warehouseId:'warehouse-uuid',unit:'件',price:75,quantity:1,taxRate:0}]})}
async function setup(shell=false){const pinia=createPinia();seed(pinia);const router=createRouter({history:createMemoryHistory(),routes:shell?[{path:'/',component:HomeView,children:[{path:'purchase-booking',component:PurchaseBook,meta:{label:'采购订单'}},{path:'supplier-manage',component:{template:'<div>供应商维护</div>'},meta:{label:'供应商管理'}}]}]:[{path:'/purchase-booking',component:PurchaseBook},{path:'/supplier-manage',component:{template:'<div>供应商维护</div>'}}]});await router.push('/purchase-booking');await router.isReady();const wrapper=mount({template:'<router-view />'},{global:{plugins:[pinia,router,ElementPlus]}});await flushPromises();return {wrapper,pinia,router}}
async function save(wrapper:Awaited<ReturnType<typeof setup>>['wrapper']){await wrapper.findAll('button').find(b=>b.text()==='保存草稿')!.trigger('click');await flushPromises()}
describe('per-row supplier purchase entry',()=>{
  it('offers only the line supplier when one product remains', async () => {
    const { wrapper } = await setup()
    try {
      expect(wrapper.find('.bulk-supplier').exists()).toBe(true)
      await wrapper.findAll('.line').at(-1)!.get('.el-button--danger').trigger('click')
      await flushPromises()
      expect(wrapper.find('.bulk-supplier').exists()).toBe(false)
      wrapper.get('.line .supplier').getComponent({name:'ElSelect'}).vm.$emit('change', '')
      await flushPromises()
      expect(wrapper.get('.checkout').text()).toContain('请选择这件商品的供货商')
      expect(wrapper.get('.checkout').text()).not.toContain('统一选择')
    } finally { wrapper.unmount() }
  })
  it('marks both missing dates and focuses the next remaining error after correction', async () => {
    const { wrapper } = await setup()
    try {
      const dates = wrapper.get('.entry-header').findAllComponents({ name: 'ElDatePicker' })
      const inputs = wrapper.findAll<HTMLInputElement>('.entry-header .el-date-editor input')
      const focus = inputs.map(input => vi.spyOn(input.element, 'focus'))
      for (const date of dates) date.vm.$emit('update:modelValue', null)
      await flushPromises()
      expect(wrapper.findAll('.field-error')).toHaveLength(0)
      await wrapper.get('.checkout button.el-button--primary').trigger('click')
      await flushPromises()
      expect(wrapper.findAll('.entry-header .field-error')).toHaveLength(2)
      expect(wrapper.get('#booking-documentDate').text()).toBe('请选择单据日期')
      expect(focus[0]).toHaveBeenCalled()
      dates[0].vm.$emit('update:modelValue', '2026-11-15')
      await flushPromises()
      expect(wrapper.findAll('.field-error')).toHaveLength(1)
      await wrapper.get('.locate-error').trigger('click')
      await flushPromises()
      expect(focus[1]).toHaveBeenCalled()
      expect(api.split).not.toHaveBeenCalled()
      dates[1].vm.$emit('update:modelValue', '2026-11-15')
      await flushPromises()
      expect(wrapper.find('.field-error').exists()).toBe(false)
      expect(wrapper.find('.locate-error').exists()).toBe(false)
    } finally { wrapper.unmount() }
  })
  it('marks every invalid numeric input, ignores optional tax and keeps zero price valid', async () => {
    const { wrapper } = await setup()
    try {
      const lines = wrapper.findAll('.line')
      const number = (index: number, field: string, value: number | undefined) =>
        lines[index].get('.' + field).getComponent({ name: 'ElInputNumber' }).vm.$emit('update:modelValue', value)
      number(0, 'price', undefined)
      number(1, 'quantity', 0)
      number(1, 'taxRate', 101)
      await save(wrapper)
      expect(wrapper.findAll('.line .field-error')).toHaveLength(3)
      expect(lines[0].get('.price .field-message').text()).toBe('请填写单价')
      expect(lines[1].get('.quantity .field-message').text()).toContain('大于 0')
      number(0, 'price', -1)
      number(1, 'quantity', 100000000)
      await save(wrapper)
      expect(lines[0].get('.price .field-message').text()).toContain('不能为负')
      expect(lines[1].get('.quantity .field-message').text()).toContain('8 位')
      number(0, 'price', 0)
      number(1, 'quantity', 2)
      number(1, 'taxRate', undefined)
      await flushPromises()
      expect(wrapper.findAll('.field-error')).toHaveLength(0)
      expect(api.split).not.toHaveBeenCalled()
      await save(wrapper)
      expect(api.split).toHaveBeenCalledOnce()
      expect(api.split.mock.calls[0][0].rows[0].price).toBe(0)
    } finally { wrapper.unmount() }
  })
  it('clears supplier warnings when a row is removed and locates failures at the retry button', async () => {
    api.supplyCatalog.mockResolvedValueOnce({ code: 500, message: '供应商加载失败' })
    const { wrapper } = await setup()
    try {
      const retry = wrapper.get('.error button')
      const focus = vi.spyOn(retry.element as HTMLButtonElement, 'focus')
      await save(wrapper)
      expect(focus).toHaveBeenCalled()
      expect(wrapper.findAll('.field-error')).toHaveLength(1)
      await retry.trigger('click')
      await flushPromises()
      expect(wrapper.find('.field-error').exists()).toBe(false)
      const lines = wrapper.findAll('.line')
      lines[1].get('.supplier').getComponent({ name: 'ElSelect' }).vm.$emit('change', '')
      await save(wrapper)
      expect(lines[1].get('.supplier.field-error').text()).toContain('请选择供货商')
      await lines[1].get('.el-button--danger').trigger('click')
      expect(wrapper.find('.field-error').exists()).toBe(false)
      expect(api.split).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('keeps the expected arrival separate from the order date and rejects earlier estimates', async () => {
    const { wrapper } = await setup()
    try {
      const dates = wrapper.get('.entry-header').findAllComponents({ name: 'ElDatePicker' })
      expect(wrapper.get('.entry-header').text()).toContain('预计到货日期')
      dates[1].vm.$emit('update:modelValue', '2026-11-14')
      await flushPromises()
      await save(wrapper)
      expect(wrapper.text()).toContain('预计到货日期不能早于单据日期')
      expect(api.split).not.toHaveBeenCalled()
      dates[1].vm.$emit('update:modelValue', '2026-11-23')
      await flushPromises()
      await save(wrapper)
      expect(api.split).toHaveBeenCalledWith(expect.objectContaining({ time: '2026-11-15', arrival: '2026-11-23' }))
    } finally { wrapper.unmount() }
  })
  beforeEach(()=>{vi.clearAllMocks();api.supplyCatalog.mockResolvedValue({code:10000,data:{canManage:false,options:[
    {id:'supplier-a',name:'实际供应商甲',number:'S1',goods:'goods-a',enabled:1},
    {id:'supplier-b',name:'实际供应商乙',number:'S2',goods:'goods-b',enabled:1}
  ]}});api.split.mockResolvedValue({code:10000,data:[{id:'order-a',number:'QA-SPLIT-001',supplier:'supplier-a',lineCount:1},{id:'order-b',number:'QA-SPLIT-002',supplier:'supplier-b',lineCount:1}]})})
  it('shows per-row supplier and correct independent group preview, without header supplier',async()=>{const {wrapper}=await setup();try{expect(wrapper.text()).toContain('本行供应商');expect(wrapper.text()).toContain('QA-SPLIT-001 · 实际供应商甲 · 1 行 · 含税 226.0000');expect(wrapper.text()).toContain('QA-SPLIT-002 · 实际供应商乙 · 1 行 · 含税 75.0000');expect(wrapper.text()).not.toContain('旧表头不得自动回填')}finally{wrapper.unmount()}})
  it('submits actual row references once, displays all returned drafts and clears only after success',async()=>{const {wrapper,pinia}=await setup();try{await save(wrapper);expect(api.split).toHaveBeenCalledTimes(1);expect(api.split).toHaveBeenCalledWith(expect.objectContaining({number:'QA-SPLIT',rows:[expect.objectContaining({goods:'goods-a',supplier:'supplier-a',warehouse:'warehouse-uuid',total:200,tpt:226}),expect.objectContaining({goods:'goods-b',supplier:'supplier-b',total:75,tpt:75})]}));expect(wrapper.text()).toContain('QA-SPLIT-001');expect(wrapper.text()).toContain('QA-SPLIT-002');expect(usePurchaseStore(pinia).getPurchaseBookData?.tableData).toHaveLength(0);expect(usePurchaseStore(pinia).getPurchaseBookData?.isAudited).toBe(false)}finally{wrapper.unmount()}})
  it('keeps every input after an atomic server rejection',async()=>{api.split.mockResolvedValue({code:9995,message:'第二家供应商已停用'});const {wrapper,pinia}=await setup();try{await save(wrapper);expect(wrapper.text()).toContain('第二家供应商已停用');expect(usePurchaseStore(pinia).getPurchaseBookData?.tableData).toHaveLength(2);expect(usePurchaseStore(pinia).getPurchaseBookData?.headerForm.documentNumber).toBe('QA-SPLIT')}finally{wrapper.unmount()}})
  it('marks every missing supplier and focuses the association action without submitting', async () => {
    api.supplyCatalog.mockResolvedValue({ code: 10000, data: { canManage: true, options: [
      { id: 'supplier-a', name: '停用供货商', goods: 'goods-a', enabled: 0 }
    ] } })
    const { wrapper } = await setup()
    try {
      expect(wrapper.text()).toContain('还有 2 行未选供货商')
      const focus = vi.spyOn(wrapper.get('.supplier-tools button').element as HTMLButtonElement, 'focus')
      await save(wrapper)
      expect(api.split).not.toHaveBeenCalled()
      expect(wrapper.findAll('.supplier.field-error')).toHaveLength(2)
      expect(wrapper.get('.locate-error').text()).toContain('共 2 处待修改')
      expect(focus).toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('uses one catalog request and respects separate buyer and catalog permissions',async()=>{
    const {wrapper}=await setup()
    try {
      expect(api.supplyCatalog).toHaveBeenCalledWith(['goods-a','goods-b'])
      expect(api.supplyCatalog).toHaveBeenCalledTimes(1)
      expect(wrapper.text()).toContain('没有能供应全部商品的供货商')
      expect(wrapper.text()).not.toContain('更多供货商')
      expect(wrapper.text()).toContain('生成 2 张订单')
    } finally { wrapper.unmount() }
  })
  it('applies an active supplier to all lines without changing master data or prices',async()=>{
    api.supplyCatalog.mockResolvedValue({code:10000,data:{canManage:false,options:[
      {id:'supplier-a',name:'实际供应商甲',number:'S1',goods:'goods-a',enabled:1},
      {id:'supplier-a',name:'实际供应商甲',number:'S1',goods:'goods-b',enabled:1},
      {id:'supplier-b',name:'实际供应商乙',number:'S2',goods:'goods-b',enabled:1}
    ]}})
    const {wrapper}=await setup()
    try {
      wrapper.get('.bulk-supplier').getComponent(ElSelectV2).vm.$emit('change','supplier-a')
      await flushPromises()
      expect(wrapper.text()).toContain('合并为 1 张采购订单')
      expect(wrapper.text()).toContain('301.0000')
      expect(wrapper.text()).toContain('QA-SPLIT · 实际供应商甲')
      expect(wrapper.text()).not.toContain('QA-SPLIT-001')
      api.split.mockResolvedValueOnce({code:10000,data:[{id:'order-a',number:'QA-SPLIT',supplier:'supplier-a',lineCount:2}]})
      await save(wrapper)
      expect(wrapper.find('.entry-header').exists()).toBe(false)
      expect(wrapper.get('.saved-row').text()).toContain('商品甲')
      expect(wrapper.get('.saved-row').text()).toContain('商品乙')
      expect(wrapper.get('h3').text()).toContain('QA-SPLIT')
      await wrapper.findAll('button').find(b=>b.text()==='新建下一单')!.trigger('click')
      expect(wrapper.find('.saved-row').exists()).toBe(false)
      expect(wrapper.get('.entry-header input').attributes('title')).not.toBe('QA-SPLIT')
      expect(api.linkSuppliers).not.toHaveBeenCalled()
      expect(api.split).toHaveBeenCalledWith(expect.objectContaining({submit:false,rows:[
        expect.objectContaining({goods:'goods-a',supplier:'supplier-a',price:100}),
        expect.objectContaining({goods:'goods-b',supplier:'supplier-a',price:75})
      ]}))
    } finally {wrapper.unmount()}
  })
  it('keeps a separate warehouse across default changes, remount, new goods and failed save', async () => {
    const {wrapper, pinia, router} = await setup(true)
    const draft = () => usePurchaseStore(pinia).getPurchaseBookData!
    const ids = () => draft().tableData.map(row => row.warehouseId)
    try {
      wrapper.findAll('.line .warehouse')[1].getComponent(ElSelectV2).vm.$emit('change','west')
      await flushPromises()
      wrapper.get('.bulk-warehouse').getComponent(ElSelectV2).vm.$emit('change','east')
      await flushPromises()
      expect(ids()).toEqual(['east','west'])
      expect(wrapper.get('.split-preview').text()).toContain('东仓 1 行')
      api.split.mockResolvedValueOnce({code:9995,message:'拒绝保存'})
      await save(wrapper)
      expect(api.split.mock.calls[0][0].rows.map((row: any) => row.warehouse)).toEqual(['east','west'])
      await router.push('/supplier-manage')
      await flushPromises()
      await router.push('/purchase-booking')
      await flushPromises()
      expect(draft().headerForm.defaultWarehouseId).toBe('east')
      expect(ids()).toEqual(['east','west'])
      await wrapper.findAll('button').find(b => b.text()==='添加商品')!.trigger('click')
      wrapper.getComponent({name:'ProductPicker'}).vm.$emit('confirm',[{id:'goods-a',name:'追加商品',unit:'件'}])
      await flushPromises()
      expect(ids()).toEqual(['east','west','east'])
      await wrapper.findAll('button').find(b => b.text()==='全部改用此仓')!.trigger('click')
      expect(ids()).toEqual(['east','east','east'])
      expect(draft().tableData.every(row => row.warehouse === '东仓')).toBe(true)
    } finally {wrapper.unmount()}
  })
  it('preserves each row supplier through the actual workspace remount',async()=>{const {wrapper,pinia,router}=await setup(true);try{await router.push('/supplier-manage');await flushPromises();await router.push('/purchase-booking');await flushPromises();expect(usePurchaseStore(pinia).getPurchaseBookData?.tableData.map(r=>r.supplierId)).toEqual(['supplier-a','supplier-b']);expect(wrapper.text()).toContain('实际供应商甲');expect(wrapper.text()).toContain('实际供应商乙')}finally{wrapper.unmount()}})
})
