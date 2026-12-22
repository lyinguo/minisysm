import { describe, expect, it } from 'vitest'
import { checkOrganizationName, namedTree, organizationRows, validParents } from './organizationNames'
import { buildDirectory } from '@/views/basicdata/customer/ownership'

const branch = { id: 'b', name: '分部', pid: 'a', sort: 0 }
const tree = [
  { id: 'a', name: '总部', sort: 0, children: [branch] },
  { id: 'c', name: '总部', sort: 1 },
  { id: '0', name: '公共组织', sort: 2 }
]
const rows = organizationRows(tree)

describe('组织结构', () => {
  it('标明同名组织和真实上级，不更改业务 ID 或原名称', () => {
    expect(rows.map(x => x.label)).toEqual(['总部（a）', '分部', '总部（c）', '公共组织'])
    expect(rows[1].path).toBe('总部（a） / 分部')
    expect(namedTree(tree)[2].name).toBe('公共组织')
    expect(namedTree(tree)[1].name).toBe('总部（c）')
    expect(tree[0].name).toBe('总部')
    const directory = buildDirectory({ organizations: tree.concat().map(({ id, name }) => ({ id, name, pid: '' })).concat(branch),
      currentUserId: 'u', users: [{ id: 'u', login: 'u', name: '示例用户', frame: 'b' }] })
    expect(directory.paths.get('b')).toBe('总部（a） / 分部')
    expect(directory.matches('b', 'u')).toBe(true)
  })
  it('新增和跨部门改名统一校验，编辑自身不误判', () => {
    for (const value of [' 总部 ', '总　部', '总 部', '　', 'A', 'a'.repeat(33)]) {
      expect(checkOrganizationName(value, rows, 'b')).toBeTruthy()
    }
    expect(checkOrganizationName('分部', rows, 'b')).toBe('')
    expect(checkOrganizationName('分部', rows, '')).toContain('重复')
    expect(checkOrganizationName('华北管理中心', rows, 'c')).toBe('')
  })
  it('排除自身、下级及代表顶层的旧标识', () => {
    expect(validParents(rows, 'a').map(row => row.id)).toEqual(['c'])
    expect(validParents(rows, 'b').map(row => row.id)).toEqual(['a', 'c'])
    expect(() => organizationRows([...tree, branch])).toThrow('标识')
  })
})
