import type { AxiosResponse } from 'axios'
import { isMutation } from './optionCache'

// The page that owns the action shows the error and decides when it can be retried.
export class ServiceBusyError extends Error {
  readonly status: number
  readonly config: AxiosResponse['config']

  constructor(readonly response: AxiosResponse, readonly responseData: unknown) {
    super(busyMessage(response, responseData))
    this.status = response.status
    this.config = response.config
  }
}

function busyMessage({ headers, status, config }: AxiosResponse, body: unknown) {
  const payload = body as { message?: unknown; msg?: unknown; data?: unknown } | undefined
  const detail = [payload?.message, payload?.msg, payload?.data]
    .find((text): text is string => typeof text === 'string' && !!text.trim())?.trim()
  const header = String(headers?.['retry-after'] ?? headers?.['Retry-After'] ?? '').trim()
  const seconds = /^\d+$/.test(header) && Number.isSafeInteger(Number(header)) ? Number(header) : 0
  const retry = seconds ? `请在 ${seconds} 秒后重试` : '请稍后重试'
  if (detail) {
    if (!seconds || /\d+\s*秒/.test(detail)) return detail
    if (/请稍后重试[。！]?$/.test(detail)) return detail.replace(/请稍后重试[。！]?$/, retry)
    return `${detail}（请等待 ${seconds} 秒）`
  }
  if (status === 429) return `操作过于频繁，${retry}`
  if (config?.method && !config.url?.startsWith('/login/') && isMutation(config.method, config.url || '')) {
    return '服务暂不可用，请先核对操作结果，避免重复提交' + (seconds ? `（请等待 ${seconds} 秒）` : '')
  }
  return `服务暂不可用，${retry}`
}

export async function serviceBusyError(response: AxiosResponse) {
  let body = response.data
  // File downloads also receive JSON when the gateway rejects the request.
  if (body instanceof Blob && body.type.includes('json')) {
    try {
      body = JSON.parse(await body.text())
    } catch {
      // A proxy can return an incomplete body. Keep the status and Retry-After.
    }
  }
  return new ServiceBusyError(response, body)
}
