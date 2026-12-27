import { onBeforeUnmount, onDeactivated, shallowReactive } from 'vue'
import { ServiceBusyError } from '@/apis/serviceBusy'

export type ChartModel =
  | { kind: 'trend'; title: string; rows: {date: string; value: number}[] }
  | { kind: 'stock' | 'funds'; rows: {name: string; value: number}[] }

export function checked<T>(result: {code: number; data?: T}) {
  if (result.code !== 10000 || result.data == null) throw new Error('统计数据不可用')
  return result.data
}

// Only the latest response may replace a section. Never reuse a failed or prior business value.
export function useDashboardPanel<T>(fallback: string, read: () => Promise<T>) {
  const state = shallowReactive({ data: undefined as T | undefined, busy: false, error: '' })
  let version = 0
  function clear() {
    version++
    state.data = undefined
    state.error = ''
    state.busy = false
  }
  async function refresh() {
    clear()
    const request = version
    state.busy = true
    try {
      const data = await read()
      if (request === version) state.data = data
    } catch (error) {
      if (request === version) state.error = error instanceof ServiceBusyError ? error.message : fallback
    } finally {
      if (request === version) state.busy = false
    }
  }
  onDeactivated(clear)
  onBeforeUnmount(clear)
  return { state, refresh }
}
