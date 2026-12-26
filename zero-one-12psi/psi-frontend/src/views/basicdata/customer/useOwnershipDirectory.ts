import { invalidateOptions } from '@/apis/optionCache'
import { onBeforeUnmount, onDeactivated, onMounted, ref, shallowRef } from 'vue'
import { CustomerAPI } from '@/apis/basicdata/customer'
import { organizationChanged } from '@/utils/organizationNames'
import { buildDirectory, type Directory } from './ownership'

function directoryFailure(error: unknown) {
  const e = error as {
    status?: number
    response?: { status?: number }
    data?: { code?: number }
    code?: string | number
    originalError?: { code?: string }
    message?: string
  } | null
  const code = e?.response?.status ?? e?.data?.code ?? e?.status ?? e?.originalError?.code ?? e?.code
  if (code === 401 || e?.message === '登录已过期，请重新登录') {
    return { message: '登录已过期，请重新登录后查看归属。', retryable: false }
  }
  if (code === 403) {
    return { message: '当前账号无权查看组织和用户，请联系管理员确认权限。', retryable: false }
  }
  if (code === 'INVALID_DIRECTORY') {
    return { message: '返回的组织或用户资料不完整，暂时无法核实归属。', retryable: false }
  }
  if (['ERR_NETWORK', 'ECONNABORTED', 'ETIMEDOUT', 408, 500, 502, 503, 504, 9994, 9998].includes(code ?? '')) {
    return { message: '暂时无法连接组织和用户服务，请稍后重新加载。', retryable: true }
  }
  return { message: '组织和用户资料未加载，暂时无法核实归属。', retryable: false }
}

export function useOwnershipDirectory() {
  const directory = shallowRef<Directory | null>(null)
  const loadingDirectory = ref(true)
  const directoryError = ref('')
  let version = 0
  let retryTimer: number | undefined
  let retryOnConnect = false

  function invalidate() {
    version++
    window.clearTimeout(retryTimer)
    retryOnConnect = false
  }

  async function loadDirectory() {
    invalidate()
    const current = version
    loadingDirectory.value = true
    directoryError.value = ''

    async function read(allowRetry: boolean) {
      try {
        const options = await CustomerAPI.getOwnershipOptions()
        if (current !== version) return
        directory.value = buildDirectory(options)
      } catch (error) {
        if (current !== version) return
        const failure = directoryFailure(error)
        // Retry only this read. Never resubmit a customer, supplier or import.
        if (allowRetry && failure.retryable) {
          retryTimer = window.setTimeout(() => void read(false), 600)
          return
        }
        directory.value = null
        directoryError.value = failure.message
        retryOnConnect = failure.retryable
      }
      loadingDirectory.value = false
    }

    await read(true)
  }

  function reloadDirectory() {
    invalidateOptions()
    return loadDirectory()
  }

  function reconnect() {
    if (retryOnConnect) void reloadDirectory()
  }
  function refreshOrganizations() {
    void reloadDirectory()
  }
  onMounted(() => {
    window.addEventListener('online', reconnect)
    window.addEventListener(organizationChanged, refreshOrganizations)
  })
  onDeactivated(invalidate)
  onBeforeUnmount(() => {
    invalidate()
    window.removeEventListener('online', reconnect)
    window.removeEventListener(organizationChanged, refreshOrganizations)
  })

  return { directory, loadingDirectory, directoryError, loadDirectory, reloadDirectory }
}
