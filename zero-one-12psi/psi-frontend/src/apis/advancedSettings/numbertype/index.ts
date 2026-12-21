import { useHttp } from '@/plugins/http'
import type { ReceiptPageJsonVO } from './type'

export function queryAllDocument(params: {
  pageIndex: number
  pageSize: number
  NumberType: string
  keyword: string
}, historical: boolean): Promise<ReceiptPageJsonVO> {
  const endpoint = historical ? 'query-all' : 'documents'
  return useHttp().get<ReceiptPageJsonVO>('/c1-systemparameters/number-type/' + endpoint, params, {
    upType: 0
  }) as Promise<ReceiptPageJsonVO>
}
