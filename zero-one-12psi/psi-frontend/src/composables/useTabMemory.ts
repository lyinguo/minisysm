import { inject, provide, watch, type InjectionKey } from 'vue'
import { useRoute } from 'vue-router'
import { useTabStore } from '@/stores/tab'

export const tabMemory: InjectionKey<Map<string, object>> = Symbol('tabMemory')

// 仅在当前工作台的打开标签内保存输入。显式刷新、关闭标签、退出均释放。
export function provideTabMemory() {
  const entries = new Map<string, object>()
  const store = useTabStore()
  const route = useRoute()
  provide(tabMemory, entries)
  watch(() => store.tabs.map(item => item.path), paths => {
    for (const path of entries.keys()) if (!paths.includes(path)) entries.delete(path)
  })
  watch(() => store.viewKey, () => entries.delete(route.path), { flush: 'sync' })
}

export function useTabMemory<T extends object>(initial: () => T): T {
  const entries = inject(tabMemory, null)
  if (!entries) return initial()
  const path = useRoute().path
  if (!entries.has(path)) entries.set(path, initial())
  return entries.get(path) as T
}
