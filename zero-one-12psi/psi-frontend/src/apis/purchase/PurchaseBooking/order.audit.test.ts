import {describe,expect,it,vi} from 'vitest'
const http=vi.hoisted(()=>({put:vi.fn(),get:vi.fn()}))
vi.mock('@/plugins/http',()=>({useHttp:()=>http,DataUpType:{json:1}}))
import { AxiosHeaders } from 'axios'
import { serviceBusyError } from '@/apis/serviceBusy'
import {PurchaseOrderAPI} from './order'
describe('order approval identifiers',()=>{
 it('preserves rate-limit status and retry timing for the reviewed order',async()=>{
   const busy=await serviceBusyError({
     status:429,statusText:'Too Many Requests',config:{headers:new AxiosHeaders()},
     headers:{'retry-after':'3'},data:{message:'系统繁忙'}
   })
   http.put.mockRejectedValueOnce(busy)
   await expect(PurchaseOrderAPI.auditPurchaseOrders(['id'],1,{id:'0'.repeat(64)})).rejects.toBe(busy)
 })
 it('sends complete UUID and long string IDs without numeric parsing',async()=>{http.put.mockResolvedValue({code:10000,data:[]});const versions={'abc123-uuid':'0'.repeat(64),'9999999999999999999':'1'.repeat(64)};await PurchaseOrderAPI.auditPurchaseOrders(['abc123-uuid','9999999999999999999'],1,versions);expect(http.put).toHaveBeenCalledWith('/j3-purchase/purchase-order/audit',{ids:['abc123-uuid','9999999999999999999'],type:1,versions},expect.anything())})
 it('rejects the whole selection instead of filtering invalid or duplicate IDs',async()=>{await expect(PurchaseOrderAPI.auditPurchaseOrders(['valid',''],1)).rejects.toThrow();await expect(PurchaseOrderAPI.auditPurchaseOrders(['valid','valid'],1)).rejects.toThrow()})
})
