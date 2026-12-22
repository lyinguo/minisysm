import type { OrganizationListDTO, OrganizationTreeDTO } from '@/apis/advancedSettings/organization/type'

export const organizationKey = (name: string) => name.replace(/[ \t\r\n　]/g, '').toLowerCase()
export const organizationChanged = 'psi:organization-changed'

export function organizationCounts(nodes: { name?: string }[]) {
  const counts = new Map<string, number>()
  for (const node of nodes) {
    const key = organizationKey(node.name || '')
    counts.set(key, (counts.get(key) ?? 0) + 1)
  }
  return counts
}

export function organizationLabel(node: { name?: string; id?: string }, counts: Map<string, number>) {
  const name = node.name || '未命名组织'
  return (counts.get(organizationKey(name)) ?? 0) > 1 ? name + '（' + node.id + '）' : name
}

export function namedTree(tree: OrganizationTreeDTO[]) {
  const all: OrganizationTreeDTO[] = []
  function visit(nodes: OrganizationTreeDTO[]) {
    for (const node of nodes) {
      all.push(node)
      if (node.children) visit(node.children)
    }
  }
  visit(tree)
  const counts = organizationCounts(all)
  function label(nodes: OrganizationTreeDTO[]): OrganizationTreeDTO[] {
    return nodes.map(node => ({
      ...node, name: organizationLabel(node, counts), children: node.children && label(node.children)
    }))
  }
  return label(tree)
}

export function organizationRows(tree: OrganizationListDTO[]) {
  const rows: (OrganizationListDTO & { ancestors: string[]; depth: number })[] = []
  const ids = new Set<string>()
  function visit(nodes: OrganizationListDTO[], ancestors: string[]) {
    for (const node of nodes) {
      if (!node.id || ids.has(node.id)) throw new Error('组织标识缺失或重复，请检查组织关系')
      ids.add(node.id)
      rows.push({ ...node, ancestors, depth: ancestors.length })
      if (node.children) visit(node.children, [...ancestors, node.id])
    }
  }
  visit(tree, [])
  const counts = organizationCounts(rows)
  const names = new Map(rows.map(node => [node.id, organizationLabel(node, counts)]))
  return rows.map(row => ({
    ...row,
    label: names.get(row.id)!,
    path: [...row.ancestors, row.id].map(id => names.get(id)).join(' / '),
    parentName: !row.pid || row.pid === '0' ? '' : names.get(row.pid) || '上级不存在',
    duplicate: (counts.get(organizationKey(row.name)) ?? 0) > 1
  }))
}

export type OrganizationRow = ReturnType<typeof organizationRows>[number]

export function checkOrganizationName(value: string, rows: OrganizationRow[], currentId: string) {
  const normalized = organizationKey(value)
  if (!normalized) return '请填写组织名称'
  if (value.trim().length > 32 || /[\r\n\t\uD800-\uDFFF]/.test(value)) return '请填写 1 至 32 个字符，不支持换行或表情'
  const conflict = rows.find(row => row.id !== currentId &&
    (organizationKey(row.name) === normalized || row.id.toLowerCase() === value.trim().toLowerCase()))
  return conflict ? '与“' + conflict.path + '”重复，请换一个名称' : ''
}

export function validParents(rows: OrganizationRow[], id: string) {
  // The legacy parent value "0" means top level, even if there is a record with ID "0".
  return rows.filter(row => row.id !== '0' && row.id !== id && !row.ancestors.includes(id))
}
