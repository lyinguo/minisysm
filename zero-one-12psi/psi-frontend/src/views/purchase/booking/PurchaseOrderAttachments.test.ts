import {beforeEach,describe,expect,it,vi} from 'vitest'
import {mount,flushPromises} from '@vue/test-utils'
import ElementPlus,{ElMessageBox} from 'element-plus'
const api=vi.hoisted(()=>({uploadAttachment:vi.fn(),removeAttachment:vi.fn(),downloadAttachment:vi.fn()}))
vi.mock('@/apis/purchase/PurchaseBooking/order',()=>({PurchaseOrderAPI:api}))
import Panel from './PurchaseOrderAttachments.vue'
const item={id:'file-a',name:'合同.txt',size:12,sha256:'a'.repeat(64),uploadedAt:'2026-11-16 12:00:00',uploaderName:'真实上传人'}
function open(disabled=false){return mount(Panel,{props:{orderId:'order-a',version:'a'.repeat(64),items:[item],disabled},global:{plugins:[ElementPlus]}})}
async function choose(wrapper:ReturnType<typeof open>){const input=wrapper.find('input[type=file]');const file=new File(['actual test bytes'],'new.txt');Object.defineProperty(input.element,'files',{value:[file],configurable:true});await input.trigger('change');return file}
describe('persisted order attachments',()=>{
 beforeEach(()=>vi.restoreAllMocks())
 it('renders the backend instant in an explicit business timezone',()=>{const wrapper=mount(Panel,{props:{orderId:'receipt-a',version:'a'.repeat(64),items:[{...item,uploadedAt:'2026-11-16 06:00:00',uploadedAtMillis:Date.UTC(2026,10,16,6,0,0)}],disabled:false},global:{plugins:[ElementPlus]}});try{expect(wrapper.text()).toContain('14:00:00 北京时间');expect(wrapper.text()).not.toContain('06:00:00')}finally{wrapper.unmount()}})
 it('uses the purchase receipt transport and label without sending to the order API',async()=>{const purchaseApi={uploadAttachment:vi.fn().mockResolvedValue({version:'e'.repeat(64),items:[item]}),removeAttachment:vi.fn(),downloadAttachment:vi.fn()};const wrapper=mount(Panel,{props:{orderId:'receipt-a',version:'a'.repeat(64),items:[],disabled:false,documentName:'采购单',api:purchaseApi},global:{plugins:[ElementPlus]}});try{const file=await choose(wrapper);await flushPromises();expect(purchaseApi.uploadAttachment).toHaveBeenCalledWith('receipt-a','a'.repeat(64),file);expect(wrapper.attributes('aria-label')).toBe('采购单附件');expect(wrapper.emitted('updated')).toHaveLength(1)}finally{wrapper.unmount()}})
 it('retains original data after an incomplete success payload',async()=>{api.uploadAttachment.mockResolvedValue({version:'',items:null});const wrapper=open();try{await choose(wrapper);await flushPromises();expect(wrapper.text()).toContain('附件返回结果不完整');expect(wrapper.emitted('updated')).toBeUndefined();expect(wrapper.text()).toContain('合同.txt')}finally{wrapper.unmount()}})
 it('uploads the selected File and emits only the server persisted metadata/version',async()=>{const result={version:'b'.repeat(64),items:[item,{...item,id:'file-b',name:'new.txt'}]};api.uploadAttachment.mockResolvedValue(result);const wrapper=open();try{const file=await choose(wrapper);await flushPromises();expect(api.uploadAttachment).toHaveBeenCalledWith('order-a','a'.repeat(64),file);expect(wrapper.emitted('updated')).toEqual([[result]]);expect(wrapper.emitted('busy')).toEqual([[true],[false]]);expect((wrapper.find('input').element as HTMLInputElement).value).toBe('')}finally{wrapper.unmount()}})
 it('keeps the original file list and document version after a stale-version rejection',async()=>{api.uploadAttachment.mockRejectedValue(new Error('采购订单已变化，请重新打开'));const wrapper=open();try{await choose(wrapper);await flushPromises();expect(wrapper.text()).toContain('采购订单已变化');expect(wrapper.text()).toContain('合同.txt');expect(wrapper.emitted('updated')).toBeUndefined()}finally{wrapper.unmount()}})
 it('only offers download for read-only documents, without empty upload controls', async () => {
   const wrapper = open(true)
   try {
     expect(wrapper.find('input').exists()).toBe(false)
     expect(wrapper.findAll('button').map(b => b.text())).toEqual(['下载'])
     expect(wrapper.get('button').attributes('disabled')).toBeUndefined()
     await wrapper.setProps({ items: [] })
     expect(wrapper.find('.order-attachments').exists()).toBe(false)
     await wrapper.setProps({ legacy: true })
     expect(wrapper.text()).toContain('旧附件暂时无法下载')
     expect(wrapper.text()).not.toContain('重新上传')
     await wrapper.setProps({ disabled: false })
     expect(wrapper.get('input').attributes('disabled')).toBeUndefined()
   } finally {
     wrapper.unmount()
   }
 })
 it('removes only after confirmation and adopts the actual new version',async()=>{vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>);const result={version:'c'.repeat(64),items:[]};api.removeAttachment.mockResolvedValue(result);const wrapper=open();try{await wrapper.findAll('button').find(b=>b.text()==='移除')!.trigger('click');await flushPromises();expect(api.removeAttachment).toHaveBeenCalledWith('order-a','file-a','a'.repeat(64));expect(wrapper.emitted('updated')).toEqual([[result]])}finally{wrapper.unmount()}})
 it('blocks repeated uploads while a real request is pending',async()=>{let complete!:(value:any)=>void;api.uploadAttachment.mockImplementation(()=>new Promise(resolve=>{complete=resolve}));const wrapper=open();try{const before=api.uploadAttachment.mock.calls.length;await choose(wrapper);await choose(wrapper);expect(api.uploadAttachment.mock.calls.length-before).toBe(1);expect(wrapper.find('input').attributes('disabled')).toBeDefined();complete({version:'d'.repeat(64),items:[item]});await flushPromises();expect(wrapper.find('input').attributes('disabled')).toBeUndefined()}finally{wrapper.unmount()}})
})
