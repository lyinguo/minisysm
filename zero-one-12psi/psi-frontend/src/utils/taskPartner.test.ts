import { describe, expect, it, vi } from 'vitest'
import { taskPartner } from './taskPartner'

const getPage = async (index: number) => ({
  code: 10000, message: 'ok',
  data: { pageIndex: index, pageSize: 1, total: 2,
    rows: [{ id: 'id-' + index, name: '同名企业', number: '1', balance: index * 10 }] }
})

describe('opening an exact task source', () => {
  it('keeps the correct balance when the same number belongs to multiple records', async () => {
    const result = await taskPartner('id-2', getPage, () => true)
    expect(result?.total).toBe(1)
    expect(result?.rows).toMatchObject([{ id: 'id-2', balance: 20 }])
  })

  it('does not substitute a record of the same name if the source has disappeared', async () => {
    await expect(taskPartner('gone', getPage, () => true)).rejects.toThrow('未找到')
  })

  it('stops looking up the source after the user starts another search', async () => {
    const current = vi.fn().mockReturnValueOnce(true).mockReturnValue(false)
    const query = vi.fn(getPage)
    expect(await taskPartner('id-2', query, current)).toBeUndefined()
    expect(query).toHaveBeenCalledTimes(1)
  })
})
