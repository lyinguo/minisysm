import { stringify } from 'qs'
import { useHttp, type RequestCallback } from '@/plugins/http'
import type {
  PageDTO,
  InventoryList,
  InventoryDetailDTO,
  InventoryListRequest,
  InventoryDetailRequest
} from './type'

const currBaseUrl = '/j2-store/inventory'
const http = useHttp()

// Spring binds list-valued @RequestParam by repeated keys, not warehouseIds[0].
const paramsSerializer = { serialize: (params: Record<string, unknown>) => stringify(params, { arrayFormat: 'repeat' }) }

// Inventory rows and ledger entries are live data. Callers own the request lifecycle.
async function readPage<T>(path: string, params: InventoryListRequest | InventoryDetailRequest) {
  const result = await http.get<PageDTO<T>>(`${currBaseUrl}/query/list/select${path}`, params, {
    paramsSerializer, showLoading: true
  })
  if (result.code !== 10000 || !result.data) throw new Error(result.message || '库存查询失败')
  return result.data
}

export const getInventoryList = (params: InventoryListRequest) =>
  readPage<InventoryList>('', params)

export const getInventoryDetailList = (params: InventoryDetailRequest) =>
  readPage<InventoryDetailDTO>('/detail', params)

/** 文件导出：getFile 返回 AxiosResponse，blob 在 response.data */
const handleBlobExport = async (
  request: Promise<any>,
  success: RequestCallback,
  fail: RequestCallback
) => {
  try {
    const res = await request
    const blob: Blob | null =
      res instanceof Blob
        ? res
        : res?.data instanceof Blob
          ? res.data
          : res?.data != null
            ? new Blob([res.data])
            : null

    if (!blob) {
      fail(new Error('导出响应为空'))
      return
    }

    const contentType = String(
      res?.headers?.['content-type'] || blob.type || ''
    ).toLowerCase()
    if (contentType.includes('application/json') || contentType.includes('text/')) {
      const text = await blob.text()
      try {
        const json = JSON.parse(text)
        fail(
          new Error(
            (typeof json.data === 'string' && json.data) ||
              json.message ||
              '导出失败'
          )
        )
      } catch {
        fail(new Error(text || '导出失败'))
      }
      return
    }

    success(blob)
  } catch (err) {
    fail(err)
  }
}

/**
 * @description 导出库存列表数据Excel
 * @param params 导出参数
 * @param success 成功回调
 * @param fail 失败回调
 */
export const exportInventoryExcel = async (
  params: InventoryListRequest,
  success: RequestCallback,
  fail: RequestCallback
) => {
  return handleBlobExport(
    http.getFile(`${currBaseUrl}/export`, params, {
      paramsSerializer,
      showLoading: true,
      responseType: 'blob',
      timeout: 600000
    }),
    success,
    fail
  )
}

/**
 * @description 导出库存详情数据Excel
 * @param id 商品ID
 * @param warehouseIds 仓库ID列表
 * @param success 成功回调
 * @param fail 失败回调
 */
export const exportInventoryDetailExcel = async (
  id: string,
  warehouseIds: string[],
  success: RequestCallback,
  fail: RequestCallback
) => {
  return handleBlobExport(
    http.getFile(
      `${currBaseUrl}/exportDetail`,
      {
        id,
        warehouseIds
      },
      {
        paramsSerializer,
        showLoading: true,
        responseType: 'blob',
        timeout: 600000
      }
    ),
    success,
    fail
  )
}

// 库存类型枚举
export const StockState = {
  NORMAL: 0, // 常规库存
  NON_ZERO: 1, // 非零库存
  WARNING: 2 // 预警库存
} as const

// 操作类型枚举
export const DirectionType = {
  DECREASE: 0, // 减少
  INCREASE: 1 // 增加
} as const
