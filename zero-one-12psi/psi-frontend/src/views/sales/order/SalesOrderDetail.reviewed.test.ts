import {beforeEach,describe,expect,it,vi} from 'vitest'
import {mount,flushPromises} from '@vue/test-utils'
import {createPinia} from 'pinia'
import {createRouter,createMemoryHistory} from 'vue-router'
import {defineComponent,reactive} from 'vue'
import ElementPlus,{ElMessageBox} from 'element-plus'
const api=vi.hoisted(()=>({getDocument:vi.fn(),getGenerateReturnData:vi.fn(),checkSales:vi.fn(),examineSales:vi.fn(),updateSale:vi.fn()}))
vi.mock('@/apis/sales/order',()=>({saleOrderApi:api}))
vi.mock('@/stores/common',()=>({useCommonStore:()=>({orgTree:[],loadOrgTree:vi.fn().mockResolvedValue([])})}))
vi.mock('@/components/documentform/DocumentForm.vue',()=>({default:{name:'DocumentForm',template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Customer.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Warehouse.vue',()=>({default:{template:'<div />'}}))
vi.mock('@/components/operationpoptable/OperationPopTable.vue',()=>({default:{template:'<div />'}}))
import {useUserStore} from '@/stores/user'
import Detail from './SalesOrderDetailDialog.vue'
import { documentNavigationKey, type DocumentNavigation } from '@/composables/useDocumentNavigation'
const Form=defineComponent({setup(_,{expose}){const formdata=reactive<Record<string,any>>({});expose({formdata});return {formdata}},template:'<input aria-label="qa-remarks" v-model="formdata.remarks" />'})
function document(checked=0,approved=0){return {version:'a'.repeat(64),header:{id:'sale-a',frame:'frame-a',number:'QA-SALE-REVIEW',time:'2026-11-15 12:00:00',customer:'customer-a',customerName:'QA customer',total:200,actual:226,money:0,cost:0,file:'[]',check:checked,examine:approved},items:[{id:'line-a',goods:'goods-a',goodsName:'QA goods',warehouse:'warehouse-a',warehouseName:'QA warehouse',unit:'unit',price:100,nums:2,discount:1,total:200,tax:.13,tat:26,tpt:226,serial:'[]'}]}}
async function open(checked=0, approved=0, navigate?: DocumentNavigation) {
  api.getDocument.mockResolvedValue({code: 10000, data: document(checked, approved)})
  const router = createRouter({history: createMemoryHistory(), routes: [{path: '/', component: {template: '<div />'}}]})
  await router.push('/')
  const wrapper = mount(Detail, {
    props: {visible: true, record: {id: 'sale-a'}},
    global: {
      plugins: [createPinia(), router, ElementPlus],
      provide: navigate ? {[documentNavigationKey]: navigate} : {},
      stubs: {DocumentForm: Form, ElDialog: {props: ['modelValue'], template: '<div v-if="modelValue"><slot /><slot name="footer" /></div>'}}
    }
  })
  await flushPromises()
  return wrapper
}
async function button(wrapper:Awaited<ReturnType<typeof open>>,name:string){await wrapper.findAll('button').find(b=>b.text()===name)!.trigger('click');await flushPromises()}
describe('reviewed sales detail actions',()=>{
 beforeEach(()=>{vi.restoreAllMocks();vi.clearAllMocks();vi.spyOn(ElMessageBox,'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>);api.checkSales.mockResolvedValue({code:10000});api.examineSales.mockResolvedValue({code:10000})})
 it('uses an in-place panel and keeps unsaved input if the close is cancelled', async () => {
   const wrapper = await open()
   try {
     expect(wrapper.get('.document-panel.sales-order-detail').attributes('data-sale-id')).toBe('sale-a')
     expect(wrapper.find('.el-dialog.is-fullscreen').exists()).toBe(false)
     const remarks = wrapper.get<HTMLInputElement>('input[aria-label="qa-remarks"]')
     await remarks.setValue('尚未保存')
     vi.mocked(ElMessageBox.confirm).mockRejectedValueOnce('cancel')
     await button(wrapper, '返回销售单列表')
     expect(wrapper.emitted('update:visible')).toBeUndefined()
     expect(remarks.element.value).toBe('尚未保存')
     await button(wrapper, '关闭')
     expect(wrapper.emitted('update:visible')).toEqual([[false]])
   } finally { wrapper.unmount() }
 })
 it('returns to the same sale after receiving money and reloads the actual balance', async () => {
   const navigate = Object.assign(vi.fn().mockResolvedValue(undefined), {
     inPlace: true, embedded: true, parentPath: '/sales-booking', back: vi.fn()
   })
   const source = document(1, 1)
   const header = { ...source.header, source: 'order-id', sourceNumber: 'SO1' }
   api.getDocument.mockResolvedValueOnce({code: 10000, data: { ...source, header: { ...header, nucleus: 0 } }})
   const wrapper = await open(1, 1, navigate)
   try {
     expect(wrapper.findAll('button').filter(b => b.text() === '返回销售订单')).toHaveLength(1)
     useUserStore().menus = [{id: 'receipt', text: '收款单', icon: '', href: '/receipt-order'}]
     await flushPromises()
     await button(wrapper, '去收款')
     expect(navigate).toHaveBeenCalledWith({path: '/receipt-order', query: {sale: 'sale-a'}}, expect.any(Function))
     expect(wrapper.emitted('update:visible')).toBeUndefined()
     expect(wrapper.vm.$router.currentRoute.value.path).toBe('/')
     api.getDocument.mockResolvedValueOnce({code: 10000, data: { ...source, header: { ...header, nucleus: 2, money: 226 } }})
     await navigate.mock.calls[0]![1]()
     await flushPromises()
     expect(wrapper.text()).toContain('本单已结清')
     expect(wrapper.text()).not.toContain('去收款')
     expect(wrapper.emitted('changed')).toHaveLength(1)
   } finally { wrapper.unmount() }
 })
 it('checks exactly the displayed version',async()=>{const wrapper=await open();try{await button(wrapper,'核对');expect(api.checkSales).toHaveBeenCalledWith(['sale-a'],true,'a'.repeat(64))}finally{wrapper.unmount()}})
 it('posts exactly the displayed checked version',async()=>{const wrapper=await open(1);try{await button(wrapper,'审核');expect(api.examineSales).toHaveBeenCalledWith(['sale-a'],true,'a'.repeat(64))}finally{wrapper.unmount()}})
 it('keeps dirty fields without automatically saving or checking them',async()=>{const wrapper=await open();try{await wrapper.find('input[aria-label="qa-remarks"]').setValue('unsaved remark');await button(wrapper,'核对');expect(api.updateSale).not.toHaveBeenCalled();expect(api.checkSales).not.toHaveBeenCalled();expect((wrapper.find('input[aria-label="qa-remarks"]').element as HTMLInputElement).value).toBe('unsaved remark')}finally{wrapper.unmount()}})
 it('does not fetch and bless a new version when the server refuses the reviewed command',async()=>{api.checkSales.mockResolvedValue({code:9995,message:'stale reviewed sale'});const wrapper=await open();try{api.getDocument.mockClear();await button(wrapper,'核对');expect(api.getDocument).not.toHaveBeenCalled();expect(wrapper.emitted('changed')).toBeUndefined()}finally{wrapper.unmount()}})
 it('rechecks dirty fields after a delayed confirmation',async()=>{let confirm!:(v:any)=>void;vi.mocked(ElMessageBox.confirm).mockImplementation(()=>new Promise(resolve=>{confirm=resolve}));const wrapper=await open();try{await button(wrapper,'核对');await wrapper.find('input[aria-label="qa-remarks"]').setValue('changed during confirmation');confirm('confirm');await flushPromises();expect(api.checkSales).not.toHaveBeenCalled()}finally{wrapper.unmount()}})
 it('refuses a delayed confirmation after the detail closes',async()=>{let confirm!:(v:any)=>void;vi.mocked(ElMessageBox.confirm).mockImplementation(()=>new Promise(resolve=>{confirm=resolve}));const wrapper=await open();try{await button(wrapper,'核对');await wrapper.setProps({visible:false});confirm('confirm');await flushPromises();expect(api.checkSales).not.toHaveBeenCalled()}finally{wrapper.unmount()}})
 it('reads actual return source and quantities instead of transferring editor memory as a saved return',async()=>{api.getGenerateReturnData.mockResolvedValue({code:10000,data:{source:'sale-a',sourceNumber:'QA-SOURCE-PREVIEW',sourceVersion:'a'.repeat(64),actual:169.5,money:0,items:[{source:'line-a',goodsName:'QA preview goods',warehouseName:'QA warehouse',unit:'unit',sourceQuantity:2,returned:0,reserved:.5,available:1.5,tpt:169.5}]}});const wrapper=await open(1,1);try{await button(wrapper,'查看可退明细');expect(api.getGenerateReturnData).toHaveBeenCalledWith('sale-a');expect(wrapper.text()).toContain('QA-SOURCE-PREVIEW');expect(wrapper.text()).toContain('169.5');expect(wrapper.text()).toContain('尚未保存退货单');expect(api.updateSale).not.toHaveBeenCalled();expect(api.examineSales).not.toHaveBeenCalled()}finally{wrapper.unmount()}})
 it('refuses a preview for a changed source without blessing its version',async()=>{api.getGenerateReturnData.mockResolvedValue({code:10000,data:{source:'sale-a',sourceNumber:'STALE-SOURCE',sourceVersion:'b'.repeat(64),items:[]}});const wrapper=await open(1,1);try{api.getDocument.mockClear();await button(wrapper,'查看可退明细');expect(wrapper.text()).not.toContain('STALE-SOURCE');expect(api.getDocument).not.toHaveBeenCalled()}finally{wrapper.unmount()}})
 it('keeps source read failures retryable without navigating to an empty return editor',async()=>{api.getGenerateReturnData.mockResolvedValue({code:403,message:'no return source grant'});const wrapper=await open(1,1);try{api.getDocument.mockClear();await button(wrapper,'查看可退明细');expect(wrapper.findAll('button').some(b=>b.text()==='关闭预览')).toBe(false);expect(api.getDocument).not.toHaveBeenCalled();expect(wrapper.emitted('changed')).toBeUndefined()}finally{wrapper.unmount()}})
 it('ignores a late source response after the source detail closes',async()=>{let complete!:(v:any)=>void;api.getGenerateReturnData.mockImplementation(()=>new Promise(resolve=>{complete=resolve}));const wrapper=await open(1,1);try{await button(wrapper,'查看可退明细');await wrapper.setProps({visible:false});complete({code:10000,data:{source:'sale-a',sourceNumber:'CLOSED-SOURCE',sourceVersion:'a'.repeat(64),items:[]}});await flushPromises();expect(wrapper.text()).not.toContain('CLOSED-SOURCE')}finally{wrapper.unmount()}})


 it('requires explicit review, posting and receipt navigation for an open sale', async () => {
   const wrapper = await open()
   try {
     expect(wrapper.get('.review-step').text()).toContain('草稿待核对')
     expect(wrapper.findAll('button').some(b => b.text() === '审核')).toBe(false)
     api.getDocument.mockResolvedValueOnce({code: 10000, data: document(1)})
     await button(wrapper, '核对')
     expect(api.examineSales).not.toHaveBeenCalled()
     expect(wrapper.get('.review-step .el-button--primary').text()).toBe('审核')
     const doc = document(1, 1)
     api.getDocument.mockResolvedValueOnce({code: 10000, data: {...doc, header: {...doc.header, nucleus: 1, money: 25}}})
     await button(wrapper, '审核')
     expect(wrapper.text()).toContain('已部分收款')
     expect(wrapper.findAll('button').some(b => b.text() === '去收款')).toBe(false)
     useUserStore().menus = [{id: 'receipt', text: '收款单', icon: '', href: '/receipt-order'}]
     await flushPromises()
     expect(wrapper.vm.$router.currentRoute.value.path).toBe('/')
     await button(wrapper, '去收款')
     expect(wrapper.vm.$router.currentRoute.value.path).toBe('/receipt-order')
     expect(wrapper.vm.$router.currentRoute.value.query).toEqual({sale: 'sale-a'})
   } finally { wrapper.unmount() }
 })
 it.each([2, undefined])('suppresses collection for fully settled or unknown state %s', async nucleus => {
   const doc = document(1, 1)
   api.getDocument.mockResolvedValueOnce({code: 10000, data: {...doc, header: {...doc.header, nucleus}}})
   const wrapper = await open(1, 1)
   try {
     useUserStore().menus = [{id: 'receipt', text: '收款单', icon: '', href: '/receipt-order'}]
     await flushPromises()
     expect(wrapper.findAll('button').some(b => b.text() === '去收款')).toBe(false)
     expect(wrapper.text()).toContain(nucleus === 2 ? '本单已结清' : '请核对应收记录')
   } finally { wrapper.unmount() }
 })

 it('keeps the saved document open for review after an edit without submitting it', async () => {
   const wrapper = await open()
   try {
     await wrapper.find('input[aria-label="qa-remarks"]').setValue('updated')
     expect(wrapper.get('.review-step .el-button--primary').text()).toBe('保存修改')
     api.updateSale.mockResolvedValueOnce({code: 10000})
     await button(wrapper, '保存修改')
     expect(api.updateSale).toHaveBeenCalledTimes(1)
     expect(api.checkSales).not.toHaveBeenCalled()
     expect(wrapper.emitted('changed')).toHaveLength(1)
     expect(wrapper.emitted('update:visible')).toBeUndefined()
     expect(wrapper.get('.review-step .el-button--primary').text()).toBe('核对')
   } finally { wrapper.unmount() }
 })
})
