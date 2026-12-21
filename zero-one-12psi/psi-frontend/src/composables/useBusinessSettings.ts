import { computed, shallowRef } from 'vue'
import { getSystemSettings } from '@/apis/advancedSettings/systemSettings'
import type { SystemDTO } from '@/apis/advancedSettings/systemSettings/type'
import type { LogisticsItem } from '@/stores/logistics'
import { usePageRevisit } from './usePageRevisit'

export const defaults = {
  crCategory: ['常规类别'], crGrade: ['常规等级'], srCategory: ['常规类别'],
  brand: [] as string[], unit: ['个', '件', '箱']
}
export type ListKey = keyof typeof defaults
export const basicKeys = ['name', 'company', 'notice', 'icp'] as const
export type BasicKey = typeof basicKeys[number]
export type SettingKey = ListKey | BasicKey | 'logistics' | 'fun'
type Fields = Record<ListKey, string[]> & Record<BasicKey, string> & {
  logistics: LogisticsItem[]
  fun: Record<string, unknown>
}

export function readSettings(rows: SystemDTO[]) {
  const fields: Fields = {
    name: '', company: '', notice: '', icp: '', logistics: [], fun: {},
    brand: [], unit: [], srCategory: [], crCategory: [], crGrade: []
  }
  const source: Partial<Record<SettingKey, SystemDTO>> = {}
  const errors: Partial<Record<SettingKey, string>> = {}
  for (const key of Object.keys(fields) as SettingKey[]) {
    const matches = rows.filter(row => row.name === key)
    if (matches.length !== 1 || !matches[0].id) {
      errors[key] = '缺少唯一配置记录，请联系管理员核对。'
      continue
    }
    const row = matches[0]
    const raw = row.info ?? ''
    try {
      if (key === 'name' || key === 'company' || key === 'notice' || key === 'icp') {
        fields[key] = raw.startsWith('"') ? JSON.parse(raw) : raw
        if (typeof fields[key] !== 'string') throw Error()
      } else {
        const value = JSON.parse(raw)
        if (key === 'fun') {
          if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error()
          fields.fun = value
        } else if (key === 'logistics') {
          if (!Array.isArray(value) || value.some(item => !item || typeof item.key !== 'string' ||
            typeof item.name !== 'string' || typeof item.enable !== 'boolean')) throw Error()
          fields.logistics = value
        } else {
          if (!Array.isArray(value) || value.some(v => typeof v !== 'string' || !v.trim())) throw Error()
          fields[key] = [...new Set<string>(value.map(v => v.trim()))]
        }
      }
      source[key] = row
    } catch {
      errors[key] = '原设置格式异常，已暂停编辑以保护原值。'
    }
  }
  return { fields, source, errors }
}

// One in-memory snapshot per signed-in workspace. Never persist company settings across logins.
const snapshot = shallowRef(readSettings([]))
let pending: Promise<ReturnType<typeof readSettings>> | undefined
let version = 0
let loadedAt = 0
export function clearSettings() {
  version++
  pending = undefined
  loadedAt = 0
  snapshot.value = readSettings([])
}
export function refreshSettings(force = false) {
  if (!force && pending) return pending
  if (!force && Date.now() - loadedAt < 30000) return Promise.resolve(snapshot.value)
  const ticket = ++version
  pending = getSystemSettings().then(response => {
    if (response.code !== 10000 || !Array.isArray(response.data)) throw Error('设置读取失败')
    const result = readSettings(response.data)
    if (ticket === version) {
      snapshot.value = result
      loadedAt = Date.now()
    }
    return result
  }).finally(() => { if (ticket === version) pending = undefined })
  return pending
}

export const workspaceSettings = computed(() => snapshot.value.fields)

export function useBusinessChoices() {
  usePageRevisit(() => refreshSettings().catch(() => undefined))
  return computed(() => {
    const fields = workspaceSettings.value
    const result = { ...defaults }
    for (const key of Object.keys(defaults) as ListKey[]) {
      if (fields[key].length) result[key] = fields[key]
    }
    return result
  })
}
