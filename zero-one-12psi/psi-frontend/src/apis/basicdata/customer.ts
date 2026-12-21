import { useHttp } from '@/plugins/http'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
import type { PageResult } from '@/apis/type'
import type { ApiResponse } from '@/apis/type'
import type { PageQuery } from '@/apis/type'

const SUCCESS_CODE = 10000
const BASE_URL = '/basic_information/customer'

function mapCustomerRow(row: any) {
  if (!row || typeof row !== 'object') {
    return null
  }
  let contacts: any[] = []
  if (row.contacts) {
    try {
      contacts = typeof row.contacts === 'string' ? JSON.parse(row.contacts) : row.contacts
    } catch {
      contacts = []
    }
  }
  const main = Array.isArray(contacts) ? contacts.find((c) => c?.isMain) || contacts[0] : null
  return {
    id: String(row.id ?? ''),
    name: row.name ?? '',
    number: row.number ?? '',
    contact_person: main?.name ?? row.contact_person ?? '',
    telephone: main?.phone ?? row.telephone ?? '',
    email: row.email ?? '',
    address: row.address ?? main?.address ?? '',
    grade: row.grade ?? '',
    category: row.category ?? '',
    username: row.user ?? row.username ?? '',
    owner_user: String(row.user ?? row.owner_user ?? ''),
    organization: String(row.frame ?? row.organization ?? ''),
    py: row.py ?? '',
    level: row.grade ?? row.level ?? '',
    bank_name: row.bank ?? row.bank_name ?? '',
    bank_account: row.account ?? row.bank_account ?? '',
    tax_number: row.tax ?? row.tax_number ?? '',
    remark: row.data ?? row.remark ?? row.memo ?? '',
    contacts: Array.isArray(contacts) ? contacts : [],
    memo: row.data ?? row.memo ?? '',
    status: row.status ?? 1,
    createTime: row.createTime ?? '',
    updateTime: row.updateTime ?? ''
  }
}

function customerPayload(data: any, mode: 'add' | 'import' | 'edit') {
  const contacts = Array.isArray(data.contacts) ? data.contacts : []
  const name = String(data.name ?? '').trim()
  const number = mode === 'add' ? '' : String(data.number ?? data.code ?? '').trim()
  if (!name) throw new Error('客户名称为必填项')
  if (mode === 'edit' && !number) throw new Error('客户编号为必填项')
  if (typeof data.organization !== 'string' || !data.organization.trim()) throw new Error('请选择所属组织')
  if (typeof data.ownerUser !== 'string' || !data.ownerUser.trim()) throw new Error('请选择跟进人')

  return {
    name,
    ...(number ? { number } : {}),
    py: String(data.py || number || name).slice(0, 32),
    frame: data.organization,
    user: data.ownerUser,
    category: data.category || '常规类别',
    grade: data.level || data.grade || '常规等级',
    bank: data.bank_name || data.bank || '',
    account: data.bank_account || data.bankAccount || '',
    tax: data.tax_number || data.taxNumber || '',
    data: data.memo ?? data.remark ?? '',
    contacts: JSON.stringify(contacts)
  }
}

export interface CustomerOwnershipOptions {
  organizations: { id: string; pid?: string | null; name: string }[]
  users: { id: string; frame: string; name: string; login: string }[]
  currentUserId: string
}

export interface Customer {
  id: string
  name: string
  number: string
  contact_person: string
  telephone: string
  organization?: string
  owner_user?: string
  level?: string
  remark?: string
  email?: string
  address?: string
  grade?: string
  category?: string
  username?: string
  memo?: string
  status?: number
  createTime?: string
  updateTime?: string
}

export interface CustomerQuery extends PageQuery {
  frame?: string
  user?: string
  ownershipPending?: boolean
  contactPerson?: string
  contactPhone?: string
  data?: string
  name?: string
  number?: string
  username?: string
  contact_person?: string
  category?: string
  grade?: string
  level?: string
  telephone?: string
  memo?: string
  page?: number
}

export interface AddCustomerRequest {
  name: string
  number: string
  contact_person: string
  telephone: string
  email?: string
  address?: string
  grade?: string
  category?: string
  username?: string
  memo?: string
}

export class CustomerAPI {
  private static http = useHttp()

  private static ok<T>(body: any): ApiResponse<T> {
    if (body?.code === SUCCESS_CODE) {
      return { code: SUCCESS_CODE, message: body.message || 'success', data: body.data as T }
    }
    throw new Error(extractErrorMessage(body))
  }

  static async getOwnershipOptions(): Promise<CustomerOwnershipOptions> {
    const body = await this.http.get(`${BASE_URL}/ownership-options`)
    if (body?.code !== SUCCESS_CODE) {
      throw Object.assign(new Error('无法读取组织和用户'), { code: body?.code })
    }
    const data = body.data as CustomerOwnershipOptions
    if (!Array.isArray(data?.organizations) || !Array.isArray(data?.users)) {
      throw Object.assign(new Error('组织或用户资料不完整'), { code: 'INVALID_DIRECTORY' })
    }
    return data
  }

  static async getCustomerList(query: CustomerQuery): Promise<ApiResponse<PageResult<Customer>>> {
    const pageIndex = Number(query.page) || Number(query.pageIndex) || 1
    const pageSize = Number(query.pageSize) || 10
    const params: Record<string, any> = { pageIndex, pageSize }
    Object.entries(query).forEach(([key, value]) => {
      if (value !== undefined && value !== null && !['page', 'pageIndex', 'pageSize'].includes(key)) {
        params[key === 'level' ? 'grade' : key] = value
      }
    })
    try {
      const body = await this.http.get(`${BASE_URL}/query-all`, params)
      const result = this.ok<PageResult<any>>(body)
      const rows = (result.data?.rows || []).map(mapCustomerRow).filter(Boolean) as Customer[]
      return {
        code: SUCCESS_CODE,
        message: result.message,
        data: {
          total: result.data?.total ?? rows.length,
          pageIndex: result.data?.pageIndex ?? pageIndex,
          pageSize: result.data?.pageSize ?? pageSize,
          pages: result.data?.pages ?? 1,
          rows
        }
      }
    } catch (error) {
      throw new Error(extractErrorMessage(error))
    }
  }

  static async getCustomerDetail(id: string): Promise<ApiResponse<Customer>> {
    if (!id?.trim()) throw new Error('客户ID不能为空')
    try {
      const body = await this.http.get(`${BASE_URL}/query-one`, { id: id.trim() })
      const result = this.ok<any>(body)
      const customer = mapCustomerRow(result.data)
      if (!customer) throw new Error('客户不存在')
      return { code: SUCCESS_CODE, message: result.message, data: customer }
    } catch (error) {
      throw new Error(extractErrorMessage(error))
    }
  }

  static async addCustomer(data: any): Promise<ApiResponse<string>> {
    try {
      const payload = customerPayload(data, 'add')
      const body = await this.http.post(`${BASE_URL}/add-customer`, payload)
      return this.ok<string>(body)
    } catch (error) {
      throw new Error(extractErrorMessage(error))
    }
  }

  static async importCustomers(rows: any[]): Promise<ApiResponse<number>> {
    if (!rows.length || rows.length > 500) throw new Error('每次导入需要 1 至 500 条客户数据')
    const body = await this.http.post(`${BASE_URL}/import`, rows.map(row => customerPayload(row, 'import')))
    return this.ok<number>(body)
  }

  static async updateCustomer(id: string, data: any): Promise<ApiResponse<string>> {
    if (!id?.trim()) throw new Error('客户ID不能为空')
    try {
      const payload = {
        id: id.trim(),
        ...customerPayload(data, 'edit')
      }
      const body = await this.http.put(`${BASE_URL}/update-customer`, payload)
      return this.ok<string>(body)
    } catch (error) {
      throw new Error(extractErrorMessage(error))
    }
  }

  static async deleteCustomer(id: string): Promise<ApiResponse<string>> {
    return this.batchDeleteCustomer([id])
  }

  static async batchDeleteCustomer(ids: string[]): Promise<ApiResponse<string>> {
    const safeIds = (ids || []).map((id) => id?.trim()).filter(Boolean) as string[]
    if (!safeIds.length) throw new Error('客户ID不能为空')
    try {
      const body = await this.http.delete(`${BASE_URL}/delete-customer-list`, { data: safeIds })
      return this.ok<string>(body)
    } catch (error) {
      throw new Error(extractErrorMessage(error))
    }
  }

  static async getCustomerNameList(): Promise<ApiResponse<Array<{ id: string; name: string }>>> {
    const list = await this.getCustomerList({ pageIndex: 1, pageSize: 1000 })
    return {
      code: SUCCESS_CODE,
      message: 'success',
      data: (list.data?.rows || []).map((item) => ({ id: item.id, name: item.name }))
    }
  }
}
