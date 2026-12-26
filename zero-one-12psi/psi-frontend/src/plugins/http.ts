import { type App, getCurrentInstance, inject, ref } from 'vue'
import type { AxiosError, AxiosResponse } from 'axios'
import { stringify } from 'qs'
import HttpClient, { closeLoading, DataUpType, showLoading } from '@/apis/http'
import type { Router } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { ElMessage } from 'element-plus'
import { integrityMessage } from '@/utils/integrityMessage'

/** 插件标识符 */
const PLUGIN_SYMBOL = Symbol('http')

/** 全局HTTP实例 */
let globalHttp: HttpClient | null = null

/** 列表查询在工作台显示进度，不锁住菜单。写操作仍使用原有遮罩。 */
export const pendingReads = ref(0)

/** 数据状态码 */
const dataCode = {
  /** 暂未登录或TOKEN已经过期 */
  UNAUTHORIZED: 401,
  /** 没有相关权限 */
  FORBIDDEN: 403,
  /** 访问页面未找到 */
  NOT_FOUND: 404,
  /** 服务器错误 */
  SERVER_ERROR: 9994,
  /** 上传参数异常 */
  PARAMS_INVALID: 9995,
  /** ContentType错误 */
  CONTENT_TYPE_ERR: 9996,
  /** 功能尚未实现 */
  API_UN_IMPL: 9997,
  /** 服务器繁忙 */
  SERVER_BUSY: 9998,
  /** 操作失败 */
  FAIL: 9999,
  /** 操作成功 */
  SUCCESS: 10000
}

/** 插件配置项 */
interface HttpPluginOptions {
  /** 路由对象 */
  router: Router
}

/**
 * 组合式函数
 * @returns 插件实例
 */
export function useHttp(): HttpClient {
  // 尝试获取当前组件实例
  const instance = getCurrentInstance()
  if (instance) {
    // 在组件上下文中，使用注入
    const plugin = inject(PLUGIN_SYMBOL) as HttpClient
    if (plugin) return plugin
  }

  // 不在组件上下文中，使用全局实例
  if (globalHttp) {
    return globalHttp
  }

  // 没有获取到插件实例，抛出异常
  throw new Error('Http plugin is not installed. Please use app.use(http) first.')
}

/** 默认导出对象 */
export default {
  /**
   * 插件安装函数
   * @param app 应用实例
   * @param options 参数选项
   */
  install: (app: App, options: HttpPluginOptions) => {
    const store = useUserStore()
    const router = options.router
    const loadingRequests = new WeakMap<object, () => void>()
    function finishRequest(config?: object) {
      if (!config) return
      loadingRequests.get(config)?.()
      loadingRequests.delete(config)
    }
    let refreshPromise: Promise<void> | null = null
    let sessionExpired = false
    // Axios 会复制配置，重试标记必须随配置传递。
    type RetryConfig = { _authRetried?: boolean }
    const isRefreshRequest = (url?: string) => !!url?.includes('/login/refresh-token')
    const expireSession = () => {
      // 先清凭证，再导航，避免登录页守卫把用户送回主页。
      store.clearSession()
      if (!sessionExpired) {
        sessionExpired = true
        ElMessage.warning('登录已过期，请重新登录')
        void router.replace('/login')
      }
    }
    const refreshSession = async () => {
      if (!refreshPromise) {
        refreshPromise = store.reloadToken().finally(() => { refreshPromise = null })
      }
      await refreshPromise
    }
    // 创建插件实例
    const http: HttpClient = new HttpClient(
      {},
      {
        requestInterceptor: (config) => {
          // 提交的时候携带登录凭证
          const token = store.getToken
          if (token) {
            sessionExpired = false
            config.headers['Authorization'] = 'Bearer ' + token
          }

          // Scope is local to this login and tab. The service checks the live role again.
          const scope = sessionStorage.getItem('psi.tradeFrame')
          const url = config.url || ''
          if (scope && store.user?.id && sessionStorage.getItem('psi.tradeActor') === String(store.user.id)
            && /^\/(j3-purchase|sale)\//.test(url) && !url.includes('/supply/frames')) {
            config.headers['X-PSI-Frame'] = encodeURIComponent(scope)
          }

          const contentType = config.headers['Content-Type']
          // 如果接口本身就提供了Content-Type，则不进行处理
          if (!contentType) {
            // 处理提交方式参数序列化操作
            const ut = config.upType
            if (ut === DataUpType.json) {
              config.headers['Content-Type'] = 'application/json;charset=UTF-8'
            } else if (ut === DataUpType.file) {
              config.headers['Content-Type'] = 'multipart/form-data'
            } else if (ut === DataUpType.stream) {
              config.headers['Content-Type'] = 'application/octet-stream'
            } else {
              config.headers['Content-Type'] = 'application/x-www-form-urlencoded;charset=UTF-8'
              if (config.data) {
                config.data = stringify(config.data, { arrayFormat: 'repeat' })
              }
            }
          }

          //显示网络加载提示
          if (config.showLoading) {
            if (config.method?.toLowerCase() === 'get') {
              pendingReads.value++
              loadingRequests.set(config, () => { pendingReads.value-- })
            } else {
              showLoading()
              loadingRequests.set(config, closeLoading)
            }
          }
          return config
        },
        requestErrorInterceptor: (error) => {
          return Promise.reject(error)
        },
        responseInterceptor: async (response): Promise<AxiosResponse> => {
          // 关闭网络加载提示
          finishRequest(response.config)
          // 二进制导出失败时，后端仍可能返回 JSON 鉴权/业务错误。
          if (response.data instanceof Blob && response.data.type.includes('json')) {
            response.data = JSON.parse(await response.data.text())
          }
          const integrityError = integrityMessage(response.data)
          if (integrityError) {
            ElMessage.warning(integrityError)
            return Promise.reject(new Error(integrityError))
          }
          // 根据状态码处理数据
          // 确保 response.data 是对象类型，避免使用 'in' 操作符时出错
          if (response.data && typeof response.data === 'object' && 'code' in response.data) {
            const data = response.data
            // 刷新接口可能用业务失败码返回失效原因，不能再次尝试刷新。
            if (isRefreshRequest(response.config.url) && data.code !== dataCode.SUCCESS) {
              expireSession()
              return Promise.reject(new Error('登录已过期，请重新登录'))
            }
            switch (data.code) {
              case dataCode.SUCCESS:
                return Promise.resolve(response)
              case dataCode.FORBIDDEN:
                ElMessage.error('权限不够，请联系管理员')
                return Promise.resolve(response)
              case dataCode.UNAUTHORIZED:
                if (typeof data.data === 'string' && data.data.includes('Jwt expired at') &&
                    !(response.config as RetryConfig)._authRetried) {
                  try {
                    await refreshSession()
                    ;(response.config as RetryConfig)._authRetried = true
                    return await http.getInstance().request(response.config)
                  } catch {
                    expireSession()
                  }
                } else {
                  expireSession()
                }
                return Promise.reject(new Error('登录已过期，请重新登录'))
              case dataCode.NOT_FOUND:
                ElMessage.warning(data.message || '404访问页面不存在')
                return Promise.resolve(response)
              case dataCode.CONTENT_TYPE_ERR:
              case dataCode.PARAMS_INVALID: {
                const paramDetail =
                  typeof data.data === 'string' && data.data.trim()
                    ? data.data
                    : data.message || '请求参数或请求头错误'
                console.error('参数错误响应:', {
                  code: data.code,
                  message: data.message,
                  data: data.data,
                  fullResponse: response.data
                })
                ElMessage.warning(paramDetail)
                return Promise.resolve(response)
              }
              case dataCode.SERVER_ERROR:
                // 服务器错误，检查是否是数据库连接超时
                const errorData = typeof data.data === 'string' ? data.data : JSON.stringify(data.data)
                let errorMessage = data.message || '服务器错误'
                
                // 优先使用 data.data 中的错误信息（如果它是字符串且不为空）
                if (typeof data.data === 'string' && data.data.trim()) {
                  // 识别数据库连接超时错误
                  if (errorData && (
                    errorData.includes('JDBC Connection') ||
                    errorData.includes('wait_timeout') ||
                    errorData.includes('CommunicationsException') ||
                    errorData.includes('autoReconnect')
                  )) {
                    errorMessage = '数据库连接超时，请稍后重试。如问题持续，请联系管理员检查数据库连接配置。'
                    console.error('数据库连接超时错误:', {
                      code: data.code,
                      message: data.message,
                      data: data.data
                    })
                  } else {
                    // 使用 data.data 中的具体错误信息（如"明细行不存在"）
                    errorMessage = data.data
                    console.error('服务器错误响应:', {
                      code: data.code,
                      message: data.message,
                      data: data.data,
                      fullResponse: response.data
                    })
                  }
                } else {
                  // data.data 不是字符串或为空，使用默认的 message
                  console.error('服务器错误响应:', {
                    code: data.code,
                    message: data.message,
                    data: data.data,
                    fullResponse: response.data
                  })
                }
                
                ElMessage.error(errorMessage)
                return Promise.reject(response)
              default: {
                // FAIL(9999) 等业务失败：优先展示 data 里的具体原因
                const detail =
                  typeof data.data === 'string' && data.data.trim()
                    ? data.data
                    : data.message || '操作失败'
                ElMessage.error(detail)
                return Promise.reject(response)
              }
            }
          }
          // 没有code存在的情况有可能是文件响应数据
          return Promise.resolve(response)
        },
        async responseErrorInterceptor(error): Promise<AxiosResponse> {
          // 关闭网络加载提示
          finishRequest(error.config)
          if (isRefreshRequest(error.config?.url)) {
            expireSession()
            return Promise.reject(new Error('登录已过期，请重新登录'))
          }
          if (error.response?.status === 401 && store.getToken) {
            const config = error.config
            if (config && !(config as RetryConfig)._authRetried) {
              try {
                await refreshSession()
                ;(config as RetryConfig)._authRetried = true
                return await http.getInstance().request(config)
              } catch {
                expireSession()
              }
            } else {
              expireSession()
            }
            return Promise.reject(new Error('登录已过期，请重新登录'))
          }
          console.error(error)
          // 网络错误处理
          if (!(error as AxiosError).response) {
            const networkError = (error as any).code === 'ECONNABORTED' ||
              (error as AxiosError).message?.includes('timeout')
              ? new Error('请求超时，请稍后重试')
              : new Error('网络错误，请检查网络连接')
            
            // 保留原始错误信息
            ;(networkError as any).originalError = error
            ;(networkError as any).config = (error as AxiosError).config
            
            return Promise.reject(networkError)
          }

          // HTTP状态码错误处理
          const status = (error as AxiosError).response?.status
          const responseData = (error as AxiosError).response?.data
          const integrityError = integrityMessage(responseData)
          if (integrityError) {
            ElMessage.warning(integrityError)
            return Promise.reject(new Error(integrityError))
          }
          
          // 尝试从响应数据中提取详细错误信息
          let errorMessage = ''
          if (responseData && typeof responseData === 'object') {
            // Spring Boot 错误格式: { timestamp, status, error, message, path }
            if ('message' in responseData && responseData.message) {
              errorMessage = String(responseData.message)
            } else if ('error' in responseData && responseData.error) {
              errorMessage = String(responseData.error)
            } else if ('msg' in responseData && responseData.msg) {
              errorMessage = String(responseData.msg)
            }
          }
          
          const commonErrors: Record<number, string> = {
            400: '请求参数错误',
            401: '未授权，请重新登录',
            403: '权限不足',
            404: '请求的资源不存在',
            408: '请求超时',
            500: '服务器内部错误',
            502: '网关错误',
            503: '服务暂不可用',
            504: '网关超时'
          }
          
          // 如果有详细错误信息，优先使用；否则使用通用错误信息
          const defaultMessage = commonErrors[status as number] || `请求失败（状态码：${status}）`
          const message = errorMessage || defaultMessage
          
          // 记录详细错误信息到控制台，方便调试
          console.error(`HTTP ${status} 错误详情:`, {
            status,
            message: errorMessage || '(无详细错误信息)',
            path: (responseData as any)?.path || (error as AxiosError).config?.url,
            timestamp: (responseData as any)?.timestamp,
            fullResponse: responseData
          })
          
          // 创建新的错误对象，但保留原始的 response 和 config 信息
          const enhancedError = new Error(message) as any
          enhancedError.response = (error as AxiosError).response
          enhancedError.config = (error as AxiosError).config
          enhancedError.status = status
          enhancedError.responseData = responseData
          
          return Promise.reject(enhancedError)
        }
      }
    )
    // 将插件实例提供给应用
    app.provide(PLUGIN_SYMBOL, http)
    // 保存到全局变量
    globalHttp = http
    console.log('Http plugin installed.')
  }
}

/**
 * 导出api/http封装的方法和属性方便统一使用
 */
export { HttpClient, closeLoading, DataUpType, showLoading }
export type { RequestCallback } from '@/apis/http'
