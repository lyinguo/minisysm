import { computed, onBeforeUnmount, onMounted, reactive, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import type { GoodSearchConfig, SearchFormData } from '@/components/goodSearchConpoent/type'
import {
  purchaseOrderTrackingFormUsingGet, purchaseOrderTrackingFormOpenApiExportUsingGet
} from '@/apis/openapi-apifox/caigoudingdangenzongbiao'
import {
  salesOrderTrackingFormUsingGet, salesOrderTrackingFormOpenApiExportUsingGet
} from '@/apis/openapi-apifox/xiaoshoudingdangenzongbiao'
import { downloadExportBlob, unwrapPage } from '@/utils/reportMappers'
import { trackingParams, trackingRows, type ApprovalScope, type TrackingKind } from './orderTracking'

export function useOrderTracking(kind: TrackingKind) {
  const purchase = kind === 'purchase'
  const title = purchase ? '采购订单跟踪表' : '销售订单跟踪表'
  const query = purchase ? purchaseOrderTrackingFormUsingGet : salesOrderTrackingFormUsingGet
  const exportFile = purchase ? purchaseOrderTrackingFormOpenApiExportUsingGet : salesOrderTrackingFormOpenApiExportUsingGet
  const goodSearchRef = ref<{ resetForm: () => void; dispose: () => void }>()
  const tableAlive = ref(true)
  const searchConfig: GoodSearchConfig = {
    inline: true, expectedArrival: purchase, showSupplier: purchase, showCustomer: !purchase, showWarehouse: true,
    showPeople: false, showUser: false, showExamine: false, showState: false, showRemark: false,
    customFields: [{
      key: 'sortType', type: 'select', label: '排列方式',
      options: [
        { label: '单据排序', value: '单据排序' },
        { label: '商品排序', value: '商品排序' }
      ]
    }]
  }
  const defaults = () => ({
    goods: '', number: '', supplier: '', customer: '', warehouse: '', state: '',
    startTime: '', endTime: '', startArrival: '', endArrival: '', sortType: '单据排序'
  })
  const searchFormData = reactive<SearchFormData>(defaults())
  const applied = shallowRef<SearchFormData>(defaults())
  const approvalScope = ref<ApprovalScope>('approved')
  const isProductSort = computed(() => applied.value.sortType === '商品排序')
  const currentPage = ref(1)
  const pageSize = ref(10)
  const total = ref(0)
  const currentPageData = shallowRef<ReturnType<typeof trackingRows>>([])
  const loading = ref(false)
  const exporting = ref(false)
  let version = 0

  async function loadPage(page: number) {
    const request = ++version
    const params = trackingParams(kind, applied.value, page, pageSize.value, approvalScope.value)
    loading.value = true
    currentPageData.value = []
    try {
      const res = await query({ params })
      if (request !== version) return
      // 参数校验的具体原因由 HTTP 拦截器提示，避免再弹一次通用错误。
      if (res.code === 9995) {
        total.value = 0
        return
      }
      const result = unwrapPage(res as { code?: number; data?: { rows?: unknown[]; total?: number } })
      currentPageData.value = trackingRows(result.rows, kind, params.type)
      total.value = result.total
      currentPage.value = page
    } catch (error: unknown) {
      if (request !== version) return
      total.value = 0
      if (error instanceof Error) ElMessage.error(error.message || '加载' + title + '失败')
    } finally {
      if (request === version) loading.value = false
    }
  }

  function handleSearchFormUpdate(data: SearchFormData) {
    Object.assign(searchFormData, data)
  }

  function handleGoodSearch(data: SearchFormData) {
    handleSearchFormUpdate(data)
    // 翻页和表格列始终使用最近一次提交的条件，不让未提交的输入改变现有报表。
    applied.value = { ...searchFormData }
    currentPage.value = 1
    return loadPage(1)
  }

  function handleRefresh() {
    goodSearchRef.value?.resetForm()
    approvalScope.value = 'approved'
    return handleGoodSearch(defaults())
  }

  function handleApprovalChange(scope: ApprovalScope) {
    if (scope === approvalScope.value) return
    approvalScope.value = scope
    currentPage.value = 1
    return loadPage(1)
  }

  function handleSizeChange(size: number) {
    pageSize.value = size
    currentPage.value = 1
    return loadPage(1)
  }

  function handleCurrentChange(page: number) {
    if (page !== currentPage.value && page > 0) return loadPage(page)
  }

  async function handleExport() {
    if (exporting.value) return
    exporting.value = true
    try {
      const params = trackingParams(kind, applied.value, 1, pageSize.value, approvalScope.value)
      const response = await exportFile({ params })
      downloadExportBlob(response, title + '_' + new Date().toISOString().slice(0, 10) + '.xlsx')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '导出失败')
    } finally {
      exporting.value = false
    }
  }

  onMounted(() => loadPage(1))
  onBeforeUnmount(() => {
    version++
    tableAlive.value = false
    currentPageData.value = []
    goodSearchRef.value?.dispose?.()
  })

  return {
    goodSearchRef, searchConfig, searchFormData, isProductSort, tableAlive, approvalScope, handleApprovalChange,
    currentPageData, currentPage, pageSize, total, loading, exporting,
    handleSearchFormUpdate, handleGoodSearch, handleRefresh, handleExport, handleSizeChange, handleCurrentChange
  }
}
