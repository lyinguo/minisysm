import { describe, expect, it, vi } from 'vitest'
import { readContacts, writeContacts, ratePercent, storedRate } from './supplierFields'
import { SupplierAPI } from '@/apis/basicdata/supplier'

const http = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn(), post: vi.fn(), delete: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => http }))

describe('supplier profile', () => {
  it('passes supplier IDs directly as the DELETE request body', async () => {
    http.delete.mockResolvedValueOnce({ code: 10000, data: 'ok' })
    await SupplierAPI.deleteSupplier(['s1'])
    expect(http.delete).toHaveBeenCalledWith('/basic_information/supplier/delete', ['s1'])
  })
  it('round-trips old contacts and keeps unrecognized fields', () => {
    const raw = '{"name":"供货联系人","tel":"001","extension":"02"}'
    const { rows } = readContacts(raw)
    expect(rows[0].phone).toBe('001')
    expect(writeContacts(raw, rows, false)).toBe(raw)
    rows[0].phone = '002'
    expect(JSON.parse(writeContacts(raw, rows, true))[0]).toMatchObject({ tel: '002', phone: '002', extension: '02' })
    expect(readContacts('联系仓库').note).toBe('联系仓库')
  })
  it('does not change stored tax conventions when editing unrelated fields', () => {
    for (const rate of [0, 0.13, 13, 17]) expect(storedRate(rate, ratePercent(rate))).toBe(rate)
    expect(storedRate(13, 9)).toBe(0.09)
  })
  it('keeps identity and organization IDs, preserves leading zeroes and excludes posted fields', async () => {
    const item = { id: 's1', name: '华南包装', number: '0002', rate: 0.13, frame: 'f1', user: 'u1', account: '001', tax: '0003' }
    http.get.mockResolvedValueOnce({ code: 10000, data: item })
    const profile = (await SupplierAPI.getSupplierDetail('s1')).data!
    expect(profile).toMatchObject({ code: '0002', taxNo: '0003', frame: 'f1', user: 'u1' })
    http.put.mockResolvedValueOnce({ code: 10000, data: 's1' })
    await SupplierAPI.updateSupplier('s1', profile)
    expect(http.put.mock.calls[0][1]).toMatchObject(item)
    expect(http.put.mock.calls[0][1]).not.toHaveProperty('balance')
    expect(http.put.mock.calls[0][1]).not.toHaveProperty('more')
  })
  it('rejects using a code as the company name and never invents an owner', async () => {
    await expect(SupplierAPI.addSupplier({ name: ' S001 ', number: 's001' })).rejects.toThrow('不能相同')
    await expect(SupplierAPI.addSupplier({ name: '东岸', number: 's001' })).rejects.toThrow('所属组织')
    expect(http.post).not.toHaveBeenCalled()
  })
  it('distinguishes single keyword search from separate name and code filters', async () => {
    http.get.mockResolvedValue({ code: 10000, data: { rows: [], total: 0 } })
    await SupplierAPI.getSupplierList({ keyword: 'S008', pageIndex: 2, pageSize: 20 })
    expect(http.get).toHaveBeenLastCalledWith(expect.stringContaining('querySupplierList'), { keyword: 'S008', pageIndex: 2, pageSize: 20 })
    await SupplierAPI.getSupplierList({ name: '东岸', code: 'S008', frame: 'f', belongUser: 'u', pageIndex: 1, pageSize: 20 })
    expect(http.get).toHaveBeenLastCalledWith(expect.any(String), expect.objectContaining({ name: '东岸', number: 'S008', frame: 'f', user: 'u' }))
  })
})
