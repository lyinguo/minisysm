import {beforeEach,describe,expect,it,vi} from 'vitest'
import {mount,flushPromises} from '@vue/test-utils'
import {createPinia} from 'pinia'
import {createRouter,createMemoryHistory} from 'vue-router'
import {defineComponent,reactive} from 'vue'
import ElementPlus,{ElMessageBox} from 'element-plus'
const api=vi.hoisted(()=>({getDocument:vi.fn(),check:vi.fn(),audit:vi.fn(),revise:vi.fn(),uploadAttachment:vi.fn(),removeAttachment:vi.fn(),downloadAttachment:vi.fn(),returnPreview:vi.fn()}))
vi.mock('@/apis/purchase/returnSource',()=>({purchaseReturnSourceApi:{preview:api.returnPreview}}))
vi.mock('@/apis/purchase/purchaseOrder',()=>({PurchaseNoteAPI:Object.assign(class FakePurchaseAPI{},api)}))
vi.mock('@/components/documentform/DocumentForm.vue',()=>({default:{name:'DocumentForm',template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Supplier.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Warehouse.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue',()=>({default:{template:'<div />'}}))
import {useUserStore} from '@/stores/user'
import Detail from './PurchaseOrderDetailDialog.vue'
const Form=defineComponent({setup(_,{expose}){const formdata=reactive<Record<string,any>>({});expose({formdata});return {formdata}},template:'<input aria-label="测试采购备注" v-model="formdata.remarks" />'})
function document(checked=0,approved=0){return {version:'a'.repeat(64),header:{id:'purchase-a',number:'QA-SNAPSHOT',time_text:'2026-11-15 12:00:00',supplier:'supplier-a',supplierName:'测试供应商',total:200,actual:226,money:0,cost:0,file:'[]',check:checked,examine:approved},items:[{id:'line-a',goods:'goods-a',goodsName:'测试商品',warehouse:'warehouse-a',warehouseName:'测试仓库',unit:'unit',price:100,nums:2,discount:0,dsc:0,total:200,tax:13,tat:26,tpt:226,serial:'[]'}]}}
async function open(checked=0,approved=0){api.getDocument.mockResolvedValue({code:10000,data:document(checked,approved)});const router=createRouter({history:createMemoryHistory(),routes:[{path:'/',component:{template:'<div />'}}]});await router.push('/');const wrapper=mount(Detail,{props:{visible:true,record:{id:'purchase-a'}},global:{plugins:[createPinia(),router,ElementPlus],stubs:{DocumentForm:Form,ElDialog:{props:['modelValue'],template:'<div v-if="modelValue"><slot /><slot name="footer" /></div>'}}}});await flushPromises();return wrapper}
async function button(wrapper:Awaited<ReturnType<typeof open>>,name:string){await wrapper.findAll('button').find(b=>b.text()===name)!.trigger('click');await flushPromises()}
describe('reviewed purchase detail actions',()=>{
 it('keeps edits on cancel and asks before returning to the list', async () => {
   const wrapper = await open()
   const confirm = vi.spyOn(ElMessageBox, 'confirm')
     .mockRejectedValueOnce('cancel')
     .mockResolvedValueOnce('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
   try {
     const field = wrapper.get('input[aria-label="测试采购备注"]')
     await field.setValue('未保存')
     await button(wrapper, '返回采购单列表')
     expect(wrapper.emitted('update:visible')).toBeUndefined()
     expect((field.element as HTMLInputElement).value).toBe('未保存')
     await button(wrapper, '返回采购单列表')
     expect(wrapper.emitted('update:visible')).toEqual([[false]])
   } finally {
     confirm.mockRestore()
     wrapper.unmount()
   }
 })
 it('opens actual return source facts without copying editable rows to browser storage',async()=>{
  api.returnPreview.mockResolvedValue({source:'purchase-a',sourceNumber:'QA-RECEIPT',sourceVersion:'a'.repeat(64),supplier:'supplier-a',supplierName:'原供应商',frame:'org',user:'actor',total:100,actual:113,items:[{source:'line-a',goodsName:'测试商品',sourceQuantity:2,returned:0,reserved:1,available:1,stockQuantity:1,price:100,tpt:113}]})
  const wrapper=await open(1,1);const storage=vi.spyOn(Storage.prototype,'setItem')
  try{await button(wrapper,'查看可退明细');expect(api.returnPreview).toHaveBeenCalledWith('purchase-a');expect(wrapper.text()).toContain('尚未生成退货单');expect(wrapper.text()).toContain('QA-RECEIPT');expect(storage).not.toHaveBeenCalledWith('PO_DETAIL_TRANSFER',expect.anything());expect(api.audit).not.toHaveBeenCalled();expect(api.revise).not.toHaveBeenCalled();await button(wrapper,'继续填写退货单');expect(wrapper.vm.$router.currentRoute.value.path).toBe('/purchase-return');expect(wrapper.vm.$router.currentRoute.value.query).toEqual({source:'purchase-a',sourceVersion:'a'.repeat(64)});expect(api.revise).not.toHaveBeenCalled()}finally{wrapper.unmount()}
 })
 it('refuses a return preview from a newer source instead of refreshing the old reviewed document',async()=>{
  api.returnPreview.mockResolvedValue({source:'purchase-a',sourceVersion:'b'.repeat(64),items:[{source:'line-a',available:1}]})
  const wrapper=await open(1,1)
  try{await button(wrapper,'查看可退明细');expect(wrapper.text()).toContain('原采购单已变化');expect(api.getDocument).toHaveBeenCalledTimes(1)}finally{wrapper.unmount()}
 })
 beforeEach(()=>{vi.restoreAllMocks();vi.clearAllMocks();vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>);api.check.mockResolvedValue({code:10000});api.audit.mockResolvedValue({code:10000})})
 it('opens with a production-shaped static API class without a component prop warning',async()=>{const warn=vi.spyOn(console,'warn').mockImplementation(()=>{});const wrapper=await open();try{expect(warn.mock.calls.some(call=>call.map(String).join(' ').includes('Invalid prop: type check failed for prop "api"'))).toBe(false)}finally{wrapper.unmount()}})
 it('adopts only the upload response version and checks with it without a hidden detail refresh',async()=>{const result={version:'b'.repeat(64),items:[{id:'file-a',name:'new.txt',size:3,sha256:'c'.repeat(64),uploadedAt:'2026-11-16 13:00:00'}]};api.uploadAttachment.mockResolvedValue(result);const wrapper=await open();try{api.getDocument.mockClear();const input=wrapper.find('input[type=file]');Object.defineProperty(input.element,'files',{value:[new File(['abc'],'new.txt')]});await input.trigger('change');await flushPromises();expect(wrapper.text()).toContain('new.txt');expect(api.getDocument).not.toHaveBeenCalled();await button(wrapper,'核对');expect(api.check).toHaveBeenCalledWith(['purchase-a'],true,'b'.repeat(64))}finally{wrapper.unmount()}})
 it('only offers upload when the purchase draft matches its saved version', async () => {
   const wrapper = await open()
   try {
     const note = wrapper.get<HTMLInputElement>('input[aria-label="测试采购备注"]')
     const original = note.element.value
     expect(wrapper.get('input[type=file]').attributes('disabled')).toBeUndefined()
     await note.setValue('尚未保存')
     expect(wrapper.find('input[type=file]').exists()).toBe(false)
     expect(wrapper.get('.review-step').text()).toContain('请先保存修改')
     await note.setValue(original)
     expect(wrapper.get('input[type=file]').attributes('disabled')).toBeUndefined()
     expect(api.uploadAttachment).not.toHaveBeenCalled()
   } finally {
     wrapper.unmount()
   }
 })
 it('disables check and close while an actual upload is pending',async()=>{let complete!:(v:any)=>void;api.uploadAttachment.mockImplementation(()=>new Promise(resolve=>{complete=resolve}));const wrapper=await open();try{const input=wrapper.find('input[type=file]');Object.defineProperty(input.element,'files',{value:[new File(['abc'],'new.txt')]});await input.trigger('change');await flushPromises();expect(wrapper.findAll('button').find(b=>b.text()==='核对')!.attributes('disabled')).toBeDefined();expect(wrapper.findAll('button').find(b=>b.text()==='关闭')!.attributes('disabled')).toBeDefined();complete({version:'b'.repeat(64),items:[]});await flushPromises();expect(wrapper.findAll('button').find(b=>b.text()==='核对')!.attributes('disabled')).toBeUndefined()}finally{wrapper.unmount()}})
 it('checks exactly the loaded version',async()=>{const wrapper=await open();try{await button(wrapper,'核对');expect(api.check).toHaveBeenCalledWith(['purchase-a'],true,'a'.repeat(64))}finally{wrapper.unmount()}})
 it('posts exactly the reviewed checked version',async()=>{const wrapper=await open(1);try{await button(wrapper,'审核');expect(api.audit).toHaveBeenCalledWith(['purchase-a'],true,'a'.repeat(64))}finally{wrapper.unmount()}})
 it('blocks checking unsaved edits and keeps them visible',async()=>{const wrapper=await open();try{await wrapper.find('input[aria-label="测试采购备注"]').setValue('未保存的备注');await button(wrapper,'核对');expect(api.check).not.toHaveBeenCalled();expect(wrapper.text()).toContain('请先保存');expect((wrapper.find('input[aria-label="测试采购备注"]').element as HTMLInputElement).value).toBe('未保存的备注')}finally{wrapper.unmount()}})
 it('does not refresh or bless a stale version after the server rejects',async()=>{api.check.mockRejectedValue(new Error('采购单已变化；本次整批未处理'));const wrapper=await open();try{api.getDocument.mockClear();await button(wrapper,'核对');expect(wrapper.text()).toContain('采购单已变化');expect(api.getDocument).not.toHaveBeenCalled();expect(wrapper.emitted('changed')).toBeUndefined()}finally{wrapper.unmount()}})
 it('rechecks local edits made while the confirmation is open',async()=>{let confirm!:(v:any)=>void;vi.mocked(ElMessageBox.confirm).mockImplementation(()=>new Promise(resolve=>{confirm=resolve}));const wrapper=await open();try{await button(wrapper,'核对');await wrapper.find('input[aria-label="测试采购备注"]').setValue('确认期间变更');confirm('confirm');await flushPromises();expect(api.check).not.toHaveBeenCalled();expect(wrapper.text()).toContain('确认期间内容发生变化')}finally{wrapper.unmount()}})

 it('leads from check to posting and only offers a payment for confirmed outstanding stock receipts', async () => {
   const wrapper = await open()
   try {
     expect(wrapper.get('.review-step').text()).toContain('草稿待核对')
     expect(wrapper.findAll('button').some(b => b.text() === '审核')).toBe(false)
     api.getDocument.mockResolvedValueOnce({code: 10000, data: document(1)})
     await button(wrapper, '核对')
     expect(api.audit).not.toHaveBeenCalled()
     expect(wrapper.get('.review-step .el-button--primary').text()).toBe('审核')
     const doc = document(1, 1)
     const posted = {...doc, header: {...doc.header, postingConfirmed: true}, settlements: []}
     api.getDocument.mockResolvedValueOnce({code: 10000, data: posted})
     await button(wrapper, '审核')
     expect(wrapper.text()).toContain('本单待付 226.0000 元')
     expect(wrapper.findAll('button').some(b => b.text() === '按本单付款')).toBe(false)
     useUserStore().menus = [{id: 'pay', text: '付款单', icon: '', href: '/payment-order'}]
     await flushPromises()
     expect(wrapper.vm.$router.currentRoute.value.path).toBe('/')
     await button(wrapper, '按本单付款')
     expect(wrapper.vm.$router.currentRoute.value.path).toBe('/payment-order')
     expect(wrapper.vm.$router.currentRoute.value.query).toEqual({purchase: 'purchase-a'})
   } finally { wrapper.unmount() }
 })
 it.each([
   {postingConfirmed: true, paymentRestriction: '付款已锁定', actual: 226},
   {postingConfirmed: false, actual: 226},
   {postingConfirmed: true, actual: 0}
 ])('does not offer payment for a restricted, unconfirmed or paid receipt %o', async patch => {
   const doc = document(1, 1)
   api.getDocument.mockResolvedValueOnce({code: 10000, data: {...doc, header: {...doc.header, ...patch}, settlements: []}})
   const wrapper = await open(1, 1)
   try {
     useUserStore().menus = [{id: 'pay', text: '付款单', icon: '', href: '/payment-order'}]
     await flushPromises()
     expect(wrapper.findAll('button').some(b => b.text() === '按本单付款')).toBe(false)
   } finally { wrapper.unmount() }
 })

 it('keeps the saved document open for review after an edit without submitting it', async () => {
   const wrapper = await open()
   try {
     await wrapper.find('input[aria-label="测试采购备注"]').setValue('updated')
     expect(wrapper.get('.review-step .el-button--primary').text()).toBe('保存修改')
     api.revise.mockResolvedValueOnce({code: 10000})
     await button(wrapper, '保存修改')
     expect(api.revise).toHaveBeenCalledTimes(1)
     expect(api.check).not.toHaveBeenCalled()
     expect(wrapper.emitted('changed')).toHaveLength(1)
     expect(wrapper.emitted('update:visible')).toBeUndefined()
     expect(wrapper.get('.review-step .el-button--primary').text()).toBe('核对')
   } finally { wrapper.unmount() }
 })
})
