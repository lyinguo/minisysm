import request from '@/apis/openapi-ts-request-shim'
import type { CustomRequestOptions } from '@/apis/openapi-ts-request-shim'
import type { SalesProfitUsingGetParams } from './types'

type Amount = number | string | null

interface ProfitFields {
  buy: Amount
  grossProfit: Amount
  grossProfitMargin: Amount
}

export interface SalesProfitLine extends ProfitFields {
  goodsName: string
  attr?: string
  unit: string
  price: Amount
  nums: Amount
  discountInfo: Amount
  totalInfo: Amount
  tax: Amount
  tpt: Amount
}

export interface SalesProfitRow extends ProfitFields {
  type: string
  frame: string
  customer: string
  time: string
  number: string
  data?: string
  total: Amount
  discount: Amount
  actual: Amount
  cost: Amount
  netProfit: Amount
  netProfitMargin: Amount
  money: Amount
  nucleus: number | string | null
  user: string
  people: string
  list?: SalesProfitLine[]
}

type Query = { params: SalesProfitUsingGetParams; options?: CustomRequestOptions }

const url = '/j5-reportmanagement/sales-profit'

export function salesProfitUsingGet({ params, options }: Query) {
  return request<{ rows: SalesProfitRow[]; total: number }>(url, {
    method: 'GET', params, ...options
  })
}

export function salesProfitOpenApiExportUsingGet({ params, options }: Query) {
  return request<Blob>(url + '/export', {
    method: 'GET', params, ...options, responseType: 'blob'
  })
}
