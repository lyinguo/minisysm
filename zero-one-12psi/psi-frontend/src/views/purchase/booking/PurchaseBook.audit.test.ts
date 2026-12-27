import {beforeEach,describe,expect,it,vi} from 'vitest'
import {mount,flushPromises} from '@vue/test-utils'
import {createPinia} from 'pinia'
import {createRouter,createMemoryHistory} from 'vue-router'
import ElementPlus, {ElMessageBox} from 'element-plus'
const api=vi.hoisted(()=>({auditPurchaseOrders:vi.fn(),orderStatus:vi.fn(),submission:vi.fn()}))
vi.mock('@/apis/purchase/PurchaseBooking/order',()=>({PurchaseOrderAPI:api}))
vi.mock('@/components/documentform/DocumentForm.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Supplier.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Warehouse.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue',()=>({default:{template:'<div />'}}))
import Detail from './PurchaseBookDetailDialog.vue'
async function open(submitted = true) {
  const router = createRouter({ history:createMemoryHistory(), routes:[{path:'/',component:{template:'<div />'}}] })
  await router.push('/')
  await router.isReady()
  const wrapper = mount(Detail, {
    props: {
      visible:true,
      record: {
        id:'actual-order-uuid',
        detailData:[{
          goods:'goods-uuid', name:'实际商品', nums:2, price:100, tax:13, tat:26, amount:200, tpt:226,
          purchaseOrderOtherDetailDTO:{
            version:'0'.repeat(64), supplier:'supplier-uuid', number:'QA-ORDER',
            time:'2026-11-15', actual:226, total:200, submitted, examine:0, state:0
          }
        }]
      }
    },
    global:{
      plugins:[createPinia(),router,ElementPlus],
      stubs:{'el-dialog':{template:'<div><slot /><slot name="footer" /></div>'}}
    }
  })
  await flushPromises()
  return wrapper
}
describe('actual order approval dialog',()=>{
 beforeEach(()=>{vi.resetAllMocks()})
 it('sends a task draft for review before offering approval with the new version', async () => {
   const confirm = vi.spyOn(ElMessageBox, 'confirm')
     .mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
   api.submission.mockResolvedValue({code:10000,data:{submitted:true,version:'2'.repeat(64)}})
   api.auditPurchaseOrders.mockResolvedValue({code:10000})
   api.orderStatus.mockResolvedValue({code:10000,data:{examine:1,state:0,version:'3'.repeat(64)}})
   const wrapper = await open(false)
   try {
     const action = () => wrapper.get('.order-progress button')
     expect(action().text()).toBe('提交审批')
     await action().trigger('click')
     await flushPromises()
     expect(api.submission).toHaveBeenCalledWith('actual-order-uuid','0'.repeat(64),true)
     expect(api.auditPurchaseOrders).not.toHaveBeenCalled()
     expect(action().text()).toBe('审核')
     await action().trigger('click')
     await flushPromises()
     expect(api.auditPurchaseOrders).toHaveBeenCalledWith(['actual-order-uuid'],1,'2'.repeat(64))
     expect(action().text()).toBe('收货及入库进度')
   } finally {
     confirm.mockRestore()
     wrapper.unmount()
   }
 })
 it('waits for server approval and status read before showing actual audited state',async()=>{api.auditPurchaseOrders.mockResolvedValue({code:10000});api.orderStatus.mockResolvedValue({code:10000,data:{examine:1,version:'1'.repeat(64)}});const wrapper=await open();try{expect(wrapper.find('.approved-stamp').exists()).toBe(false);await wrapper.findAll('button').find(b=>b.text()==='审核')!.trigger('click');await flushPromises();expect(api.auditPurchaseOrders).toHaveBeenCalledWith(['actual-order-uuid'],1,'0'.repeat(64));expect(api.orderStatus).toHaveBeenCalledWith('actual-order-uuid');expect(wrapper.find('.approved-stamp').exists()).toBe(true);expect(wrapper.emitted('audit')).toHaveLength(1)}finally{wrapper.unmount()}})
 it('keeps rejection visible and never fakes an audited stamp',async()=>{api.auditPurchaseOrders.mockResolvedValue({code:9995,message:'供货关系已停用'});const wrapper=await open();try{await wrapper.findAll('button').find(b=>b.text()==='审核')!.trigger('click');await flushPromises();expect(wrapper.text()).toContain('供货关系已停用');expect(wrapper.find('.approved-stamp').exists()).toBe(false);expect(api.orderStatus).not.toHaveBeenCalled();expect(wrapper.emitted('audit')).toBeUndefined()}finally{wrapper.unmount()}})
 it('asks before reversing and uses the refreshed version only after confirmation', async () => {
   api.auditPurchaseOrders.mockResolvedValue({code:10000})
   api.orderStatus.mockResolvedValueOnce({code:10000,data:{examine:1,version:'1'.repeat(64)}})
     .mockResolvedValueOnce({code:10000,data:{examine:0,version:'2'.repeat(64)}})
   const confirm = vi.spyOn(ElMessageBox, 'confirm').mockRejectedValueOnce('cancel')
     .mockResolvedValueOnce('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
   const wrapper = await open()
   try {
     await wrapper.get('.order-progress button').trigger('click')
     await flushPromises()
     expect(wrapper.get('.order-progress button').text()).toBe('收货及入库进度')
     expect(wrapper.get('.next-step').text()).toContain('到货后')
     await wrapper.get('.detail-actions .reverse').trigger('click')
     await flushPromises()
     expect(confirm.mock.calls[0][0]).toContain('QA-ORDER')
     expect(api.auditPurchaseOrders).toHaveBeenCalledTimes(1)
     expect(wrapper.find('.approved-stamp').exists()).toBe(true)
     await wrapper.get('.detail-actions .reverse').trigger('click')
     await flushPromises()
     expect(api.auditPurchaseOrders).toHaveBeenNthCalledWith(1,['actual-order-uuid'],1,'0'.repeat(64))
     expect(api.auditPurchaseOrders).toHaveBeenNthCalledWith(2,['actual-order-uuid'],0,'1'.repeat(64))
     expect(wrapper.find('.approved-stamp').exists()).toBe(false)
   } finally {
     confirm.mockRestore()
     wrapper.unmount()
   }
 })
 it('shows the full number and the current step on task links without list row metadata', async () => {
   const wrapper = await open()
   const number = 'CG20261226000000000000000001-001'
   const record = (examine:number, state:number) => ({
     id:'task-order',
     detailData:[{
       goods:'item', name:'商品', nums:1, tpt:50,
       purchaseOrderOtherDetailDTO:{version:'a'.repeat(64), submitted:!examine, number, examine, state}
     }]
   })
   try {
     await wrapper.setProps({record:record(0,0)})
     await flushPromises()
     expect(wrapper.get('.number-input').text()).toBe(number)
     expect(wrapper.get('.order-progress').text()).toContain('待审核')
     expect(wrapper.get('.order-progress button').text()).toBe('审核')
     await wrapper.setProps({record:record(1,1)})
     await flushPromises()
     expect(wrapper.get('.next-step').text()).toContain('已部分入库')
     expect(wrapper.get('.order-progress button').text()).toBe('收货及入库进度')
     await wrapper.setProps({record:record(1,2)})
     await flushPromises()
     expect(wrapper.get('.next-step').text()).toContain('已全部入库')
     expect(api.auditPurchaseOrders).not.toHaveBeenCalled()
   } finally { wrapper.unmount() }
 })

})
