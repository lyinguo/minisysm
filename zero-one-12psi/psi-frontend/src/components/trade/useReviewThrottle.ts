import { computed, onScopeDispose, ref } from 'vue'
import { ServiceBusyError } from '@/apis/serviceBusy'

// A rejected command is still the user's decision. A timer only unlocks the button.
export function useReviewThrottle() {
  const action = ref('')
  const remaining = ref(0)
  let timer: ReturnType<typeof setInterval> | undefined
  function reset() {
    clearInterval(timer)
    remaining.value = 0
    action.value = ''
  }
  function rejected(error: unknown, step: string) {
    if (!(error instanceof ServiceBusyError) || error.status !== 429) return false
    reset()
    action.value = step
    const headers = error.response.headers
    const retry = String(headers?.['retry-after'] ?? headers?.['Retry-After'] ?? '').trim()
    const seconds = /^\d+$/.test(retry) ? Number(retry) : NaN
    const deadline = Number.isSafeInteger(seconds) && seconds > 0 && seconds <= 86400
      ? Date.now() + seconds * 1000 : Date.now() + 1000
    function tick() {
      remaining.value = Math.max(0, Math.ceil((deadline - Date.now()) / 1000))
      if (!remaining.value) clearInterval(timer)
    }
    tick()
    timer = setInterval(tick, 1000)
    return true
  }
  onScopeDispose(reset)
  const waiting = computed(() => remaining.value > 0)
  const notice = computed(() => !action.value ? '' :
    '系统繁忙，' + action.value + '请求未受理。单据已保存，无需重新开单。' +
    (waiting.value ? remaining.value + ' 秒后可重试。' : '请核对后再次点击“' + action.value + '”。'))
  return { notice, waiting, rejected, reset }
}
