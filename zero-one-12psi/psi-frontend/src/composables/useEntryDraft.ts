import { onBeforeUnmount, onMounted, watch, type WatchStopHandle } from 'vue'
import { ElMessage } from 'element-plus'

const prefix = 'psi.entry.v1:'
const lifetime = 24 * 60 * 60 * 1000

// A login instance is a per-login nonce, separate from the authentication token.
// Expire drafts on sign-out. Never restore them across logins or trade organizations.
export function clearEntryDrafts(instance: string | null) {
  if (!instance) return
  try {
    for (const key of Object.keys(localStorage))
      if (key.startsWith(prefix + encodeURIComponent(instance) + ':')) localStorage.removeItem(key)
  } catch { /* storage is optional */ }
}

export function entryCache(name: string) {
  try {
    const instance = localStorage.getItem('psi.loginInstance')
    if (!instance) return
    const actor = sessionStorage.getItem('psi.tradeActor') || ''
    const frame = sessionStorage.getItem('psi.tradeFrame') || ''
    const key = prefix + [instance, actor, frame, name].map(encodeURIComponent).join(':')
    const active = () => instance === localStorage.getItem('psi.loginInstance')
    let last = localStorage.getItem(key)
    return {
      read() {
        if (!last || !active()) return
        try {
          if (last !== localStorage.getItem(key)) return
          const item = JSON.parse(last)
          if (item.expires > Date.now() && item.value && Array.isArray(item.value.rows)) return item.value
        } catch { /* damaged or incompatible cache */ }
        localStorage.removeItem(key)
        last = null
      },
      save(value: object | null) {
        if (!active()) return
        if (last !== localStorage.getItem(key)) throw new Error('另一窗口已更新草稿，当前窗口已停止暂存')
        if (value === null) {
          localStorage.removeItem(key)
          last = null
        } else {
          const next = JSON.stringify({ expires: Date.now() + lifetime, value })
          localStorage.setItem(key, next)
          last = next
        }
      }
    }
  } catch { return }
}

// Only new, direct entries participate. Linked documents and existing draft IDs
// must be read from the server with their live revision and availability.
export function useEntryDraft<T extends { rows: unknown[] }>(
  name: string, enabled: boolean, snapshot: () => T | null,
  restore: (value: T) => boolean
) {
  if (!enabled) return
  const cache = entryCache(name)
  if (!cache) return
  let stopped = false
  let pending = false
  let timer: ReturnType<typeof setTimeout> | undefined
  let unwatch: WatchStopHandle | undefined
  function flush() {
    clearTimeout(timer)
    if (!pending || stopped) return
    pending = false
    try { cache!.save(snapshot()) }
    catch (error) {
      stopped = true
      ElMessage.warning(error instanceof Error && error.message.startsWith('另一窗口') ? error.message : '浏览器暂存不可用，请及时保存单据')
    }
  }
  onMounted(() => {
    const value = cache.read()
    if (value) {
      try {
        if (restore(value)) ElMessage.info('已恢复本机暂存的单据明细。请核对数量和价格，收付款信息和附件需重新填写')
      } catch { ElMessage.warning('暂存内容无法恢复，请重新核对后开单'); return }
    }
    unwatch = watch(snapshot, value => {
      pending = true
      clearTimeout(timer)
      if (!value) flush()
      else timer = setTimeout(flush, 350)
    }, { deep: true })
    window.addEventListener('pagehide', flush)
  })
  onBeforeUnmount(() => {
    unwatch?.()
    window.removeEventListener('pagehide', flush)
    flush()
  })
}
