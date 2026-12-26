import {beforeEach,describe,expect,it,vi} from 'vitest'
import {mount,flushPromises} from '@vue/test-utils'
import {createPinia} from 'pinia'
import {createRouter,createMemoryHistory} from 'vue-router'
import {defineComponent,reactive} from 'vue'
import ElementPlus from 'element-plus'
import {ElMessage} from 'element-plus'
const api=vi.hoisted(()=>({updatePurchaseOrder:vi.fn(),auditPurchaseOrders:vi.fn(),orderStatus:vi.fn(),submission:vi.fn()}))
vi.mock('@/apis/purchase/PurchaseBooking/order',()=>({PurchaseOrderAPI:api}))
vi.mock('@/components/documentform/DocumentForm.vue',()=>({default:{name:'DocumentForm',template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Supplier.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Warehouse.vue',()=>({default:{name:'WarehousePicker',emits:['confirm'],template:'<div />'}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue',()=>({default:{template:'<div />'}}))
import Detail from './PurchaseBookDetailDialog.vue'
const Form=defineComponent({setup(_, {expose}){const formdata=reactive<Record<string,any>>({});expose({formdata});return {formdata}},template:'<div><span class="person-name">{{formdata.relatedPersonName}}</span><span class="net">{{formdata.documentCost}}</span><span class="actual">{{formdata.actualAmount}}</span></div>'})
async function open(){const router=createRouter({history:createMemoryHistory(),routes:[{path:'/',component:{template:'<div />'}}]});await router.push('/');await router.isReady();const wrapper=mount(Detail,{attachTo:document.body,props:{visible:true,record:{id:'order-uuid',detailData:[{goods:'goods-uuid',name:'真实商品',unit:'unit',warehouse:'warehouse-uuid',warehouseName:'真实仓库',nums:.5,price:1.0001,discount:10,dsc:.05,tax:13,tat:.0585,amount:.4501,tpt:.5086,purchaseOrderOtherDetailDTO:{version:'0'.repeat(64),supplier:'supplier-uuid',supplierName:'真实供应商',people:'people-uuid',peopleName:'真实关联人员',number:'QA-DETAIL',time:'2026-11-15',arrivalTime:'2026-11-16',actual:.5086,total:.4501,file:'["existing-attachment"]',examine:0}}]}},global:{plugins:[createPinia(),router,ElementPlus],stubs:{DocumentForm:Form,'el-dialog':{props:['modelValue'],template:'<div v-if="modelValue"><slot /><slot name="footer" /></div>'}}}});await flushPromises();return wrapper}
describe('full order detail editing',()=>{
 it('edits the warehouse on every draft line, then saves an exception by ID',async()=>{
   api.updatePurchaseOrder.mockResolvedValue({code:10000})
   const wrapper=await open()
   try {
     const record=JSON.parse(JSON.stringify(wrapper.props('record')))
     record.detailData.push({...record.detailData[0],goods:'second-product',name:'第二件商品'})
     await wrapper.setProps({record})
     await flushPromises()
     const choose=async(button:string,id:string,name:string)=>{
       await wrapper.findAll('button').find(b=>b.text()===button)!.trigger('click')
       await flushPromises()
       const section=wrapper.get(button==='更换统一仓库' ? '.draft-warehouse' : '.el-table__row')
       section.getComponent({name:'ElPopover'}).getComponent({name:'WarehousePicker'}).vm.$emit('confirm',{id,name})
       await flushPromises()
     }
     await choose('更换统一仓库','east','东仓')
     expect(wrapper.findAll('button').filter(b=>b.text()==='东仓')).toHaveLength(2)
     await choose('东仓','west','西仓')
     expect(wrapper.get('.draft-warehouse').text()).toContain('1 行已单独选仓')
     await wrapper.findAll('button').find(b=>b.text()==='保存')!.trigger('click')
     await flushPromises()
     expect(api.updatePurchaseOrder.mock.calls[0][0].purchaseOrderInfoDTOList.map((row:any)=>row.warehouse)).toEqual(['west','east'])
   }finally{wrapper.unmount()}
 })
 beforeEach(()=>{vi.resetAllMocks();vi.spyOn(ElMessage,'error')})
 it('shows reference names and submits original IDs, net/tax totals, discount and attachment without data loss',async()=>{api.updatePurchaseOrder.mockResolvedValue({code:10000});const wrapper=await open();try{expect(wrapper.find('.person-name').text()).toBe('真实关联人员');expect(wrapper.findAll('button').find(b=>b.text()==='保存')!.attributes('disabled')).toBeUndefined();await wrapper.findAllComponents({name:'ElButton'}).find(b=>b.text()==='保存')!.trigger('click');await flushPromises();expect(api.updatePurchaseOrder).toHaveBeenCalledWith(expect.objectContaining({supplier:'supplier-uuid',people:'people-uuid',total:.4501,actual:.5086,logistics:'',file:'["existing-attachment"]',purchaseOrderInfoDTOList:[expect.objectContaining({discount:10,dsc:.05,total:.4501,tat:.0585,tpt:.5086})]}));expect(wrapper.emitted('save')).toHaveLength(1)}finally{wrapper.unmount()}})
 it('recalculates changed discount at four decimals and retains the open document after rejection',async()=>{api.updatePurchaseOrder.mockResolvedValue({code:9995,message:'订单已关联采购单'});const wrapper=await open();try{const input=wrapper.find('input[aria-label="减免百分比"]');await input.setValue('20');await input.trigger('change');await flushPromises();expect(wrapper.find('.net').text()).toBe('0.4001');expect(wrapper.find('.actual').text()).toBe('0.4521');expect(wrapper.findAll('button').find(b=>b.text()==='保存')!.attributes('disabled')).toBeUndefined();await wrapper.findAllComponents({name:'ElButton'}).find(b=>b.text()==='保存')!.trigger('click');await flushPromises();expect(api.updatePurchaseOrder).toHaveBeenCalledWith(expect.objectContaining({total:.4001,actual:.4521,purchaseOrderInfoDTOList:[expect.objectContaining({discount:20,dsc:.1,tat:.052,tpt:.4521})]}));expect(wrapper.emitted('save')).toBeUndefined();expect(wrapper.emitted('update:visible')).toBeUndefined()}finally{wrapper.unmount()}})
 it('clears optional reference display when switching orders and saves without a fabricated person or carrier',async()=>{api.updatePurchaseOrder.mockResolvedValue({code:10000});const wrapper=await open();try{const record=JSON.parse(JSON.stringify(wrapper.props('record')));record.detailData[0].purchaseOrderOtherDetailDTO.people='';record.detailData[0].purchaseOrderOtherDetailDTO.peopleName='';await wrapper.setProps({record});await flushPromises();expect(wrapper.find('.person-name').text()).toBe('');await wrapper.findAll('button').find(b=>b.text()==='保存')!.trigger('click');await flushPromises();expect(api.updatePurchaseOrder).toHaveBeenCalledWith(expect.objectContaining({people:'',logistics:''}));expect(wrapper.emitted('save')).toHaveLength(1)}finally{wrapper.unmount()}})

 it('cancels the old close reset when another order is opened during the animation',async()=>{api.updatePurchaseOrder.mockResolvedValue({code:10000});const wrapper=await open();try{await wrapper.setProps({visible:false});const record=JSON.parse(JSON.stringify(wrapper.props('record')));record.id='next-order-uuid';record.detailData[0].purchaseOrderOtherDetailDTO.number='QA-NEXT';await wrapper.setProps({record,visible:true});await new Promise(resolve=>setTimeout(resolve,350));await flushPromises();expect(wrapper.find('.person-name').text()).toBe('真实关联人员');await wrapper.findAll('button').find(b=>b.text()==='保存')!.trigger('click');await flushPromises();expect(api.updatePurchaseOrder).toHaveBeenCalledWith(expect.objectContaining({id:'next-order-uuid',number:'QA-NEXT'}))}finally{wrapper.unmount()}})

 it('blocks submission and approval of locally changed rows while retaining the edits', async () => {
   const wrapper = await open()
   try {
     const input = wrapper.find('input[aria-label="减免百分比"]')
     await input.setValue('20')
     await input.trigger('change')
     const action = wrapper.get('.order-progress button')
     expect(action.text()).toBe('提交审批')
     expect(action.attributes('disabled')).toBeDefined()
     await action.trigger('click')
     await flushPromises()
     expect(wrapper.findAll('button').some(button => button.text() === '审核')).toBe(false)
     expect(api.submission).not.toHaveBeenCalled()
     expect(api.auditPurchaseOrders).not.toHaveBeenCalled()
     expect(wrapper.text()).toContain('请先保存')
     expect((input.element as HTMLInputElement).value).toBe('20')
     expect(wrapper.emitted('audit')).toBeUndefined()
   } finally { wrapper.unmount() }
 })

})
