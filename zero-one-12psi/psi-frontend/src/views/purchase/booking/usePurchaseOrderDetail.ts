import { onBeforeUnmount, onDeactivated, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import { PurchaseOrderAPI, type PurchaseOrderDetailResponse } from '@/apis/purchase/PurchaseBooking/order'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'

type Order = { id?: string | number; auditStatus?: string }

/** Always read the selected order from the server, including its review version. */
export function usePurchaseOrderDetail() {
  const currentRow = shallowRef<(Order & { detailData: PurchaseOrderDetailResponse }) | null>(null)
  const detailVisible = ref(false)
  const loadingDetail = ref(false)
  let sequence = 0

  function releaseDetail() {
    sequence++
    currentRow.value = null
    detailVisible.value = loadingDetail.value = false
  }

  async function openDetail(row: Order) {
    if (!row.id) {
      ElMessage.warning('订单缺少编号，请刷新后重试')
      return
    }
    const request = ++sequence
    loadingDetail.value = true
    try {
      const response = await PurchaseOrderAPI.getPurchaseOrderDetail(row.id)
      if (request !== sequence) return
      if (response.code !== 10000 || !response.data || (Array.isArray(response.data) && !response.data.length)) {
        ElMessage.error(response.message || '未能读取采购订单，请刷新后重试')
        return
      }
      currentRow.value = { ...row, detailData: response.data }
      detailVisible.value = true
    } catch (error) {
      if (request === sequence) ElMessage.error(extractErrorMessage(error))
    } finally {
      if (request === sequence) loadingDetail.value = false
    }
  }

  onDeactivated(releaseDetail)
  onBeforeUnmount(releaseDetail)
  return { detailVisible, currentRow, loadingDetail, openDetail, releaseDetail }
}
