import {beforeEach,describe,expect,it,vi} from 'vitest'
import {shallowMount,flushPromises} from '@vue/test-utils'
import {ElMessage,ElMessageBox} from 'element-plus'
const api=vi.hoisted(()=>({deletePurchaseOrders:vi.fn(),importTemplate:vi.fn(),exportSimpleReport:vi.fn()}))
const searchCurrent=vi.hoisted(()=>vi.fn())
const resetCurrent=vi.hoisted(()=>vi.fn())
vi.mock('@/apis/purchase/PurchaseBooking/order',()=>({PurchaseOrderAPI:api}))
vi.mock('@/components/goodSearchConpoent',()=>({PurchaseSearchForm:{name:'PurchaseSearchForm',methods:{search:searchCurrent,resetForm:resetCurrent},template:'<div />'}}))
vi.mock('./PurchaseBookDetailDialog.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/operationbuttons/OperationButtons.vue',()=>({default:{name:'OperationButtons',props:['exportSimpleReportApi','selectedOrderIds'],template:'<div />'}}))
import Form from './PurchaseBookForm.vue'

function open(){return shallowMount(Form,{global:{stubs:{PurchaseSearchForm:false,ElButton:{template:'<button @click="$emit(\'click\')"><slot /></button>'},ElTable:{name:'ElTable',template:'<div />'},OperationButtons:true,PurchaseBookDetailDialog:true}}})}
describe('order batch deletion result',()=>{
 it('refreshes the current page without resetting its filters',async()=>{const wrapper=open();try{await flushPromises();searchCurrent.mockClear();resetCurrent.mockClear();await wrapper.findAll('button').find(button=>button.text()==='刷新')!.trigger('click');await flushPromises();expect(resetCurrent).not.toHaveBeenCalled();expect(searchCurrent).toHaveBeenCalledWith()}finally{wrapper.unmount()}})
 it('refreshes an imported order with the existing filters instead of an empty query',async()=>{const wrapper=open();try{await flushPromises();searchCurrent.mockClear();wrapper.findComponent({name:'OperationButtons'}).vm.$emit('import-data',{success:true,result:{message:'已导入草稿'}});await flushPromises();expect(searchCurrent).toHaveBeenCalledWith();expect(searchCurrent).not.toHaveBeenCalledWith({})}finally{wrapper.unmount()}})
 it('passes the full selected set to simple export instead of only the shared button first ID',async()=>{const wrapper=open();try{wrapper.findComponent({name:'ElTable'}).vm.$emit('selection-change',[{id:'actual-a'},{id:'actual-b'}]);await flushPromises();await wrapper.findComponent({name:'OperationButtons'}).props('exportSimpleReportApi')('actual-a');expect(api.exportSimpleReport).toHaveBeenCalledWith('actual-a,actual-b')}finally{wrapper.unmount()}})
 beforeEach(()=>{vi.restoreAllMocks();api.deletePurchaseOrders.mockReset();vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as any);vi.spyOn(ElMessage,'error').mockImplementation(()=>({close(){}}) as any);vi.spyOn(ElMessage,'success').mockImplementation(()=>({close(){}}) as any)})
 it('keeps selection and reports server refusal without claiming success',async()=>{const wrapper=open();try{wrapper.findComponent({name:'ElTable'}).vm.$emit('selection-change',[{id:'real-order',auditStatus:'未审核',stockStatus:'未入库'}]);await flushPromises();api.deletePurchaseOrders.mockResolvedValue({code:9995,message:'已有收货单，不能删除'});await wrapper.findAll('button').find(b=>b.text()==='删除草稿')!.trigger('click');await flushPromises();expect(api.deletePurchaseOrders).toHaveBeenCalledWith(['real-order']);expect(ElMessage.error).toHaveBeenCalledWith('已有收货单，不能删除');expect(ElMessage.success).not.toHaveBeenCalled();expect(wrapper.findAll('button').some(b=>b.text()==='删除草稿')).toBe(true)}finally{wrapper.unmount()}})
 it('does not partially delete a selection containing missing IDs',async()=>{const wrapper=open();try{wrapper.findComponent({name:'ElTable'}).vm.$emit('selection-change',[{id:'real-order',auditStatus:'未审核',stockStatus:'未入库'},{auditStatus:'未审核',stockStatus:'未入库'}]);await flushPromises();await wrapper.findAll('button').find(b=>b.text()==='删除草稿')!.trigger('click');await flushPromises();expect(api.deletePurchaseOrders).not.toHaveBeenCalled();expect(ElMessage.error).toHaveBeenCalledWith('选中的单据包含无效订单ID，请刷新列表后重新选择')}finally{wrapper.unmount()}})
})
