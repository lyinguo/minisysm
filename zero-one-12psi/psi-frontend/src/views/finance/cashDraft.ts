import { onMounted, ref, shallowRef } from 'vue'
import { useHttp } from '@/plugins/http'

export type Operation = 'transfer' | 'income' | 'expense'
export type Choice = { id: string; name: string; number?: string; balance?: number }
type Options = {
  frame: string; user: string; accounts: Choice[]
  categories?: Choice[]; people: Choice[]
}
export function endpoint(kind: Operation) {
  return kind === 'transfer' ? '/allot' : '/finance/other-' + kind
}
export const label = (c: Choice) => [c.name, c.number].filter(Boolean).join(' · ')
export const today = () => new Intl.DateTimeFormat('sv-SE', {
  year: 'numeric', month: '2-digit', day: '2-digit'
}).format(new Date())

export function useCashDraft(kind: Operation) {
  const http = useHttp()
  const options = shallowRef<Options>()
  const busy = ref(false)
  const error = ref('')
  const saved = ref('')
  async function load() {
    if (busy.value) return
    busy.value = true
    error.value = ''
    try {
      const r = await http.get<Options>(endpoint(kind) + '/cash-options', {}, { showLoading: false })
      if (r.code !== 10000 || !r.data?.frame || !Array.isArray(r.data.accounts))
        throw new Error(r.message || '账户资料暂时不可用')
      options.value = r.data
    } catch (e) {
      options.value = undefined
      error.value = e instanceof Error ? e.message : '账户资料加载失败'
    } finally { busy.value = false }
  }
  async function save(payload: object) {
    if (busy.value || saved.value || !options.value) return
    busy.value = true
    error.value = ''
    try {
      const r = await http.post<string>(endpoint(kind) + (kind === 'transfer' ? '/addAllot' : '/add'), payload)
      if (r.code !== 10000 || !r.data || typeof r.data !== 'string')
        throw new Error(r.message || '保存失败，请按编号查单核实')
      saved.value = r.data
    } catch (e) {
      error.value = e instanceof Error ? e.message : '保存结果未知，请按单号查单后再试'
    } finally { busy.value = false }
  }
  onMounted(load)
  return { busy, error, options, saved, load, save }
}
