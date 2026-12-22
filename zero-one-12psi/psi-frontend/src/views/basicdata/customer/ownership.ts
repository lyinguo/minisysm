import type { CustomerOwnershipOptions } from '@/apis/basicdata/customer'
import { organizationCounts, organizationLabel } from '@/utils/organizationNames'

export function buildDirectory(data: CustomerOwnershipOptions) {
  const organizations = new Map(data.organizations.map(org => [org.id, org]))
  const paths = new Map<string, string>()
  const countsByName = organizationCounts(data.organizations)
  for (const org of data.organizations) {
    const names = []
    const seen = new Set<string>()
    let item = organizations.get(org.id)
    while (item && !seen.has(item.id)) {
      seen.add(item.id)
      names.unshift(organizationLabel(item, countsByName))
      item = item.pid && item.pid !== '0' ? organizations.get(item.pid) : undefined
    }
    paths.set(org.id, names.join(' / '))
  }
  const users = new Map(data.users.map(user => [user.id, {
    ...user, label: user.name && user.name !== user.login ? `${user.name}（${user.login}）` : user.login || user.name
  }]))
  const people = [...users.values()].filter(user => paths.has(user.frame))
  const counts = new Map<string, number>()
  for (const user of people) counts.set(user.frame, (counts.get(user.frame) ?? 0) + 1)
  const departments = [...paths].map(([value, path]) => ({
    value, label: path, count: counts.get(value) ?? 0
  })).sort((a, b) => Number(!a.count) - Number(!b.count) || a.label.localeCompare(b.label, 'zh-CN'))
  const matches = (organization?: string, owner?: string) =>
    !!organization && !!owner && paths.has(organization) && users.get(owner)?.frame === organization
  const me = users.get(data.currentUserId)
  return { paths, users, people, departments, matches, me: me && paths.has(me.frame) ? me : undefined }
}

export type Directory = ReturnType<typeof buildDirectory>

export function departmentLabel(directory: Directory, organization: string) {
  return directory.paths.get(organization) || (organization ? '组织已失效' : '未分配组织')
}

export function ownerLabel(directory: Directory, organization: string, ownerUser: string) {
  if (directory.matches(organization, ownerUser)) {
    return directory.users.get(ownerUser)?.label || '请重新分配'
  }
  return directory.users.has(ownerUser) && directory.paths.has(organization) ? '组织不一致' : '请重新分配'
}
