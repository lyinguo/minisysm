<template>
  <div class="purchase-book-form trade-register">
    <el-alert v-if="batchAuditError" :title="batchAuditError" type="error" :closable="false" show-icon />
    <!-- 顶部操作栏 -->
    <div class="toolbar">
      <div class="toolbar-left">
        <!-- 左上角搜索组件 -->
        <PurchaseSearchForm
          v-model:page-index="currentPage"
          :default-days="0"
          :initial-number="routeNumber"
          :page-size="pageSize"
          class="mr-8"
          @search="handlePurchaseSearch"
          @loading-change="listBusy = $event"
          @load-error="queryError = $event"
          ref="purchaseSearchRef"
        />
      </div>
      <div class="toolbar-right">
        <div class="btn-join">
          <OperationButtons
            :show-add="false"
            :show-batch="true"
            :show-refresh="false"
            :table-columns="columns"
            :import-api="handleImportFile"
            :import-template-api="PurchaseOrderAPI.importTemplate.bind(PurchaseOrderAPI)"
            import-instructions="先下载模板并阅读“填写说明”，第3行开始填写资料编号。供应商需有启用的商品供货关系；每张订单一家供应商。自动计算金额留空，重复单号整批拒绝，仅保存未审核草稿。"
            :template-file-name="'采购订单导入模板'"
            :export-simple-report-api="handleExportSimpleReport"
            :selected-order-ids="selectedOrderIds"
            :export-detail-report-api="handleExportDetailReport"
            export-file-name="简单报表导出"
            export-detail-file-name="详细报表导出"
            @import-data="onImportData"
          />
          <el-button :loading="refreshing" plain @click="onRefresh">刷新</el-button>
        </div>
      </div>
    </div>

    <el-alert v-if="queryError" :title="queryError" type="error" :closable="false" show-icon>
      <el-button link @click="onRefresh">重新加载</el-button>
    </el-alert>
    <div v-if="selected.length && !listBusy" class="selected-actions">
      <strong>已选 {{ selected.length }} 张订单</strong>
      <el-button v-if="canApprove" type="primary" :disabled="batchAuditBusy" @click="onBatchExamine(0)">批量审核</el-button>
      <el-button v-else-if="canReverse" :disabled="batchAuditBusy" @click="onBatchExamine(1)">批量反审核</el-button>
      <span v-else class="selection-hint" role="alert">请分开选择未入库的已审核和未审核订单。有入库记录时先查看收货进度。</span>
      <el-button v-if="canDelete" :disabled="batchAuditBusy" @click="onBatchDelete" type="danger" plain>删除草稿</el-button>
    </div>

    <div class="table-section">
      <!-- 表格滚动容器 -->
      <div ref="registerGrid" class="table-wrapper">
        <el-table
          ref="tableRef"
          v-loading="listBusy || batchAuditBusy"
          empty-text="没有符合条件的采购订单，可调整条件或点击重置"
          :data="pagedData" scrollbar-always-on max-height="clamp(300px, 100vh - 340px, 760px)"
          border
          style="width: 100%"
          :header-cell-style="{ background: '#fafafa' }"
          @selection-change="handleSelectionChange"
        >
          <el-table-column fixed="left" type="selection" width="42" align="center" />

          <!-- 动态列 -->
          <RegisterColumns :columns="columns" :summary-width="compact ? summaryWidth : 0" />
          <el-table-column fixed="right" label="下一步" :width="compact ? 108 : 210" align="center">
            <template #default="{row}">
              <div class="op-row">
                <el-button link type="primary" :loading="loadingDetail && currentRow?.id === row.id"
                  @click="openDetail(row)">{{ row.auditStatus === '待审核' ? '查看并审核' : row.auditStatus === '已审核' ? (['未入库','部分入库'].includes(row.stockStatus) ? '详情与收货' : '查看详情') : '详情' }}</el-button>
                <OrderSubmission v-if="['未审核','待审核'].includes(row.auditStatus) && row.stockStatus === '未入库'"
                  :key="row.id" size="small" :id="String(row.id)" :number="row.orderNo" :version="row.version"
                  :supplier="row.supplier" :submitted="row.auditStatus === '待审核'"
                  @changed="purchaseSearchRef?.search?.()" />
                <el-button v-if="row.auditStatus === '未审核' && row.stockStatus === '未入库'"
                  link type="danger" @click="onDelete(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
        </div>

      <!-- 底部状态栏 -->
      <div class="status-bar">
        <div class="status-left">
          <el-pagination
            background
            :pager-count="5" :layout="compact ? 'prev, pager, next, total' : 'prev, pager, next, sizes, jumper, total'"
            :total="total"
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            @current-change="handlePageChange"
            @size-change="handleSizeChange"
          />
        </div>
        <div class="status-right">
          <span>本页单据金额：{{ totalAmount.toLocaleString('zh-CN', { maximumFractionDigits: 4 }) }}</span>
          <span class="ml-24">本页实际金额：{{ totalRealAmount.toLocaleString('zh-CN', { maximumFractionDigits: 4 }) }}</span>
        </div>
      </div>
    </div>
    <PurchaseBookDetailDialog
      v-model:visible="detailVisible"
      :record="currentRow"
      @save="handleDetailSave"
      @audit="purchaseSearchRef?.search?.()"
    />
  </div>
</template>

<script setup lang="ts">
import {
  ref,
  reactive,
  inject,
  watch,
  computed,
  onMounted,
  nextTick
} from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { bookingColumns, useRegisterLayout } from '@/components/trade/registerColumns'
import RegisterColumns from '@/components/trade/RegisterColumns.vue'
import '@/components/trade/register.css'
import { routeLocationKey } from 'vue-router'
import { useDocumentList } from '@/composables/useDocumentList'
import OrderSubmission from './OrderSubmission.vue'
import PurchaseBookDetailDialog from './PurchaseBookDetailDialog.vue'
import type { PurchaseOrderListQuery, PurchaseOrderListItem } from '@/apis/purchase/PurchaseBooking/order'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'
import type { PageDTO } from '@/apis/type'

/** 外部组件 */
import { PurchaseSearchForm } from '@/components/goodSearchConpoent'
import OperationButtons from '@/components/operationbuttons/OperationButtons.vue'

const detailVisible = ref(false)
const currentRow = ref<Partial<RowData> | null>(null)
const route = inject(routeLocationKey, undefined)
const { registerGrid, compact, summaryWidth } = useRegisterLayout()
const routeNumber = typeof route?.query.number === 'string' ? route.query.number : ''
let detailRequest = 0
const loadingDetail = ref(false)
const listBusy = ref(false)
const queryError = ref('')

const openDetail = async (row: Partial<RowData>) => {
  if (!row.id) {
    ElMessage.warning('订单ID不存在，无法获取详情')
    return
  }

  const request = ++detailRequest
  loadingDetail.value = true
  try {
    // 调用接口获取订单详情
    const response = await PurchaseOrderAPI.getPurchaseOrderDetail(row.id)
    if (request !== detailRequest) return

    if (response.code === 10000 && response.data) {
      // 将详情数据传递给对话框
      currentRow.value = {
        ...row,
        detailData: response.data
      }
      detailVisible.value = true
    } else {
      ElMessage.error(response.message || '获取订单详情失败')
    }
  } catch (error: any) {
    if (request !== detailRequest) return
    console.error('获取订单详情失败:', error)
    const errorMessage = error?.response?.data?.message || error?.message || '获取订单详情失败，请稍后重试'
    ElMessage.error(errorMessage)
  } finally {
    if (request === detailRequest) loadingDetail.value = false
  }
}

// An approval link must open its own order, even if the cached list has other filters.
watch(() => route?.path === '/purchase-booking-report' ? route.query.order : undefined, (id) => {
  if (typeof id === 'string' && id) void openDetail({ id })
  else { detailRequest++; loadingDetail.value = false }
}, { immediate: true })

const handleDetailSave = (payload: any) => {
  // 保存操作已在 PurchaseBookDetailDialog 组件内部完成
  // 这里只需要关闭对话框并刷新列表
  detailVisible.value = false
  // 保存成功后刷新列表
  purchaseSearchRef.value?.search?.()
}

interface RowData {
  version?: string
  id?: number | string
  org: string
  supplier: string
  date: string
  orderNo: string
  amount: number
  realAmount: number
  arrivalDate: string
  contact: string
  auditStatus: string
  stockStatus: string
  maker: string
  remark: string
  detailData?: any // 详情数据
}

/* 表格数据 */
const tableData = ref<RowData[]>([])

const columns = bookingColumns(false)

/* 选择 / 排序 */
const selected = ref<RowData[]>([])
const unreceived = computed(() => selected.value.every(row => row.stockStatus === '未入库'))
const canApprove = computed(() => unreceived.value && selected.value.every(row => ['未审核', '待审核'].includes(row.auditStatus)))
const canDelete = computed(() => canApprove.value && selected.value.every(row => row.auditStatus === '未审核'))
const canReverse = computed(() => unreceived.value && selected.value.every(row => row.auditStatus === '已审核'))
const handleSelectionChange = (rows: RowData[]) => {
  batchAuditError.value = ''
  selected.value = rows
}

// Keep invalid selections visible to validation; document numbers are never IDs.
const selectedOrderIds = computed(() => selected.value.map(row => String(row.id ?? '').trim()))
const handleExportSimpleReport = async (_orderId: string | number) => {
  return PurchaseOrderAPI.exportSimpleReport(selectedOrderIds.value.join(','))
}
const handleExportDetailReport = async (ids: (string | number)[]) => {
  return PurchaseOrderAPI.exportDetailReport(ids)
}

/* 合计 / 分页 */
const totalAmount = computed(() => tableData.value.reduce((s, r) => s + Number(r.amount || 0), 0))
const totalRealAmount = computed(() => tableData.value.reduce((s, r) => s + Number(r.realAmount || 0), 0))
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0) // 总条数
const pagedData = computed(() => {
  // 后端分页，直接返回所有数据
  return tableData.value
})

/** ---------------- 搜索组件对接 ---------------- */
const purchaseSearchRef = ref<InstanceType<typeof PurchaseSearchForm> | null>(null)

// 将后端数据转换为前端 RowData 格式
const convertToRowData = (item: PurchaseOrderListItem): RowData => {
  return {
    id: item.id,
    version: item.version,
    org: item.frameName || item.frame || '—',
    supplier: item.supplierName || item.supplier || '—',
    date: item.documentTime || '',
    orderNo: item.number || '',
    amount: typeof item.total === 'string' ? parseFloat(item.total) || 0 : item.total || 0,
    realAmount: typeof item.actual === 'string' ? parseFloat(item.actual) || 0 : item.actual || 0,
    arrivalDate: item.arrivalTime || '',
    contact: item.peopleName || item.people || '—',
    auditStatus: item.examineName || (({'0':'未审核','1':'已审核'} as Record<string,string>)[String(item.examine)] ?? `异常(${item.examine ?? '空'})`),
    stockStatus: item.stateName || (({'0':'未入库','1':'部分入库','2':'已入库','3':'关闭'} as Record<string,string>)[String(item.state)] ?? `异常(${item.state ?? '空'})`),
    maker: item.userName || item.user || '—',
    remark: item.data || ''
  }
}

// 处理采购搜索组件的搜索事件
const handlePurchaseSearch = (query: PurchaseOrderListQuery, result: PageDTO<PurchaseOrderListItem>) => {
  // 更新表格数据
  tableData.value = (result.rows || []).map(convertToRowData)
  total.value = result.total || 0

  selected.value = []
  tableRef.value?.clearSelection?.()
}

const refreshing = ref(false)
const onRefresh = async () => {
  if (listBusy.value || refreshing.value) return
  refreshing.value = true
  try {
    if (await purchaseSearchRef.value?.search()) ElMessage.success('已刷新')
  } finally {
    refreshing.value = false
  }
}

const handleImportFile = (file: File) => PurchaseOrderAPI.importPurchaseOrders(file)
const onImportData = (event: { success: boolean; result?: { data?: string } }) => {
  if (!event.success) return
  ElMessage.success(event.result?.data || '已导入采购订单草稿，请核对后提交审批')
  void purchaseSearchRef.value?.search()
}

/* 删除 */
const onDelete = (row: RowData) => {
  ElMessageBox.confirm(`确定删除采购订单草稿【${row.orderNo}】吗？仅未审核、未执行且无关联单据的订单可删除，删除后无法恢复。`, '提示', {
      type: 'warning',
    confirmButtonText: '删除',
      cancelButtonText: '取消'
  })
    .then(async () => {
      if (row.id == null) throw new Error('单据缺少ID，请刷新列表后重试')
      const response = await PurchaseOrderAPI.deletePurchaseOrders([row.id])
      if (response.code !== 10000) throw new Error(response.message || '删除失败')
      // 删除成功后重新加载列表
      purchaseSearchRef.value?.search?.()
      ElMessage.success('删除成功')
    })
    .catch((error) => {
      if (error !== 'cancel' && error !== 'close') ElMessage.error(error instanceof Error ? error.message : '删除失败')
    })
}

/* 批量审核/反审核 */
const batchAuditBusy = ref(false)
const batchAuditError = ref('')
const onBatchExamine = async (type: 0 | 1) => {
  if (batchAuditBusy.value || listBusy.value) return
  batchAuditError.value = ''
  const rows = [...selected.value]
  if (!rows.length) { ElMessage.warning('请先选择要操作的单据'); return }
  const requiredStatus = type === 0 ? '未审核' : '已审核'
  if (rows.some(row => row.auditStatus !== requiredStatus && !(type === 0 && row.auditStatus === '待审核'))) {
    batchAuditError.value = '选中订单状态不符合本次操作，本次未处理任何订单，请核对全部选择'
    return
  }
  const orderIds = rows.map(row => String(row.id ?? '').trim())
  if (orderIds.length > 200 || orderIds.some(id => !id || id === '0') || new Set(orderIds).size !== orderIds.length) {
    batchAuditError.value = '选中订单包含缺失或重复ID，本次整批未处理，请刷新列表重新选择'
    return
  }
  if (rows.some(row => !/^[0-9a-f]{64}$/.test(row.version || ''))) {
    batchAuditError.value = '选中订单缺少读取版本，请刷新列表核对后重新选择，本次整批未处理'
    return
  }
  const versions = Object.fromEntries(rows.map((row,index) => [orderIds[index],row.version!]))
  const actionName = type === 0 ? '审核' : '反审核'
  let committed = false
  batchAuditBusy.value = true
  try {
    await ElMessageBox.confirm(
      '确认' + actionName + '选中的 ' + rows.length + ' 张采购订单？' +
      rows.map(row => row.orderNo).slice(0, 3).join('、') + (rows.length > 3 ? ' 等。' : '。') +
      (type === 0 ? '审核订单不会入库或付款。' : '有后续业务的订单不能反审核。'),
      '批量' + actionName, { confirmButtonText: '确认' + actionName, cancelButtonText: '返回核对' }
    )
    if (listBusy.value || rows.some((row, i) => selected.value[i] !== row) || rows.length !== selected.value.length) {
      batchAuditError.value = '选中订单已变化，请重新选择'
      return
    }
    const response = await PurchaseOrderAPI.auditPurchaseOrders(orderIds, type === 0 ? 1 : 0, versions)
    if (response.code !== 10000) throw new Error(response.message || '整批审核失败')
    committed = true
    selected.value = []
    tableRef.value?.clearSelection()
    await purchaseSearchRef.value?.search?.()
    if (queryError.value) throw new Error(queryError.value)
    ElMessage.success(`${actionName}成功！共处理 ${orderIds.length} 条单据`)
  } catch (error: any) {
    if (error === 'cancel' || error === 'close') return
    batchAuditError.value = committed ? '操作已提交，但列表刷新失败，请手动刷新核对' : error?.message || '操作失败，请刷新列表核对后重试'
    ElMessage.error(batchAuditError.value)
  } finally { batchAuditBusy.value = false }
}

/* 批量删除 */
const onBatchDelete = () => {
  const rows = [...selected.value]
  if (listBusy.value || batchAuditBusy.value) return
  if (rows.length === 0) {
    ElMessage.warning('未选择要删除的数据！')
    return
  }

  ElMessageBox.confirm(
    `确定删除选中的 ${selected.value.length} 条采购订单草稿吗？仅未审核、未执行且无关联单据的订单可删除；删除后无法恢复。任一订单不符合条件时，整批保留。`,
    '提示',
    {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    }
  )
    .then(async () => {
      if (listBusy.value || rows.some((row, i) => selected.value[i] !== row) || rows.length !== selected.value.length) {
        ElMessage.warning('选中订单已变化，请重新选择')
        return
      }
      const orderIds = rows
        .map(row => row.id)
        .filter(id => id !== undefined && id !== null && String(id).trim() !== '' && String(id) !== '0') as (number | string)[]

      if (orderIds.length === 0) {
        ElMessage.error('选中的单据缺少订单ID，无法执行删除操作')
        return
      }

      if (orderIds.length !== rows.length || new Set(orderIds.map(String)).size !== rows.length) {
        ElMessage.error('选中的单据包含无效订单ID，请刷新列表后重新选择')
        return
      }

      try {
        // 调用批量删除接口
        const response = await PurchaseOrderAPI.deletePurchaseOrders(orderIds)
        if (response.code !== 10000) throw new Error(response.message || '删除失败，所选订单已保留')

        // 清空选中项
        selected.value = []
        if (tableRef.value) {
          tableRef.value.clearSelection()
        }

        // 重新加载列表
        purchaseSearchRef.value?.search?.()

        ElMessage.success(`删除成功！共删除 ${orderIds.length} 条单据`)
      } catch (error: any) {
        console.error('批量删除失败:', error)
        const errorMessage = error?.response?.data?.message || error?.message || '删除失败，请稍后重试'
        ElMessage.error(errorMessage)
      }
    })
    .catch(() => {})
}

const tableRef = ref()
// 分页变化处理
const handlePageChange = (page: number) => {
  currentPage.value = page
  // 分页变化会自动触发 PurchaseSearchForm 的搜索
}

// 每页条数变化处理
const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  // 分页变化会自动触发 PurchaseSearchForm 的搜索
}

useDocumentList(detailVisible, () => purchaseSearchRef.value?.search?.(), () => {
  detailRequest++
  loadingDetail.value = false
  currentRow.value = null
  selected.value = []
  tableRef.value?.clearSelection?.()
}, 'order')

onMounted(async () => {
  await nextTick()
  void purchaseSearchRef.value?.search?.()
})
</script>
