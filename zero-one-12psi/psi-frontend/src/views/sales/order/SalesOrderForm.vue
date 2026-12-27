<template>
  <div v-show="!detailVisible" class="sales-order-form trade-register">
    <!-- 顶部操作栏 -->
    <div class="toolbar">
      <div class="toolbar-left">
        <!-- 左上角搜索组件 -->
        <DocumentListSearch :compact="compact" kind="sale" :initial-number="routeNumber" @search="onGoodSearch" />
      </div>
      <div class="toolbar-right">
        <div class="btn-join">
          <template v-if="selected.length">
            <el-button v-if="canCheck" :disabled="batchReviewBusy" type="primary" plain @click="reviewBatch(false, true)">核对</el-button>
            <el-button v-if="canAudit" :disabled="batchReviewBusy" type="primary" plain @click="reviewBatch(true, true)">审核</el-button>
            <el-button v-if="canUncheck" :disabled="batchReviewBusy" @click="reviewBatch(false, false)">反核对</el-button>
            <el-button v-if="canReverse" :disabled="batchReviewBusy" @click="reviewBatch(true, false)">反审核</el-button>
            <el-button v-if="canDelete" :disabled="batchReviewBusy" @click="onBatchDelete" type="danger" plain>删除</el-button>
            <span v-if="!canCheck && !canAudit && !canUncheck && !canReverse" class="selection-hint">请选择审核状态相同的销售单</span>
          </template>
          <el-button :loading="refreshing" plain @click="onRefresh">刷新</el-button>
        </div>
      </div>
    </div>

    <el-alert v-if="queryError" :title="queryError" type="error" :closable="false" show-icon><el-button link @click="loadSaleList">重新加载</el-button></el-alert>
    <div class="table-section">
      <!-- 表格滚动容器 -->
      <div ref="registerGrid" class="table-wrapper">
        <el-table
          ref="tableRef"
          :data="pagedData" scrollbar-always-on max-height="clamp(300px, 100vh - 340px, 760px)"
          v-loading="listLoading"
          empty-text="没有符合条件的销售单，可调整条件或点击重置"
          border
          style="width: 100%"
          :header-cell-style="{ background: '#fafafa' }"
          @selection-change="handleSelectionChange"
        >
          <!-- 左侧固定选择列 -->
          <el-table-column fixed="left" type="selection" width="42" align="center" />

          <RegisterColumns :columns="columns" :summary-width="compact ? summaryWidth : 0" />
          <el-table-column prop="writeoffStatus" label="核销状态" width="108" align="center" />
          <el-table-column prop="feeStatus" label="费用状态" width="108" align="center" />
          <el-table-column prop="invoiceStatus" label="发票状态" width="108" align="center" />
          <!-- 制单人 -->
          <el-table-column
            prop="maker"
            label="制单人"
            width="100"
            align="center"
            header-align="center"
          />

          <!-- 备注信息 -->
          <el-table-column
            prop="remark"
            label="备注信息"
            width="160"
            align="center"
            header-align="center"
            :show-overflow-tooltip="true"
          />

          <!-- 操作列 -->
          <el-table-column fixed="right" label="下一步" :width="compact ? 108 : 160" align="center">
            <template #default="{ row }">
              <div class="op-row">
                <el-button type="primary" link @click="openDetail(row)">
                  {{ row.auditStatus === '已审核'
                    ? (row.writeoffStatus === '已核销' ? '已结清 · 详情' : '查看出库与收款')
                    : (row.checkStatus === '已核对' ? '去审核出库' : '去核对') }}
                </el-button>
                <el-button v-if="row.auditStatus === '未审核' && row.checkStatus === '未核对'" type="danger" link @click="onDelete(row)">
                  删除
                </el-button>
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
            :total="serverTotal"
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
          />
        </div>
        <div class="status-right">
          <span>本页单据金额：{{ totalBillAmount.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
          <span class="ml-24">本页实际金额：{{ totalRealAmount.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
          <span class="ml-24">本页单据收款：{{ totalReceipt.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
          <span class="ml-24">本页单据费用：{{ totalFee.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
        </div>
      </div>
    </div>

  </div>
  <SalesOrderDetailDialog
    v-if="detailVisible"
    v-model:visible="detailVisible"
    :record="currentRow"
    @changed="loadSaleList"
  />
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch, inject } from 'vue'
import { routeLocationKey } from 'vue-router'
import { useDocumentList } from '@/composables/useDocumentList'
import { ElMessage, ElMessageBox } from 'element-plus'
import { billColumns, useRegisterLayout } from '@/components/trade/registerColumns'
import RegisterColumns from '@/components/trade/RegisterColumns.vue'
import '@/components/trade/register.css'
import SalesOrderDetailDialog from './SalesOrderDetailDialog.vue'

import DocumentListSearch from '@/components/trade/DocumentListSearch.vue'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'

// 导入销售单API
import { saleOrderApi } from '@/apis/sales/order'
import type { SaleQueryParams } from '@/apis/sales/order/type'

/** 表格行结构 */
interface RowData {
  version?: string
  id: string
  org: string
  customer: string
  customerId?: string
  frame?: string
  billTime: string
  billNo: string
  billAmount: number
  realAmount: number
  receiptAmount: number
  feeAmount: number
  relatedPerson: string
  auditStatus: string
  writeoffStatus: string
  feeStatus: string
  invoiceStatus: string
  checkStatus: string
  maker: string
  remark: string
}

/* 当前页只展示服务器实际返回的单据。 */
const columns = billColumns(true)

const tableData = ref<RowData[]>([])
const serverTotal = ref(0)
const listLoading = ref(false)
const queryError = ref('')
let querySequence = 0

// 从后端加载销售单列表
async function loadSaleList() {
  const sequence = ++querySequence
  listLoading.value = true
  queryError.value = ''
  try {
    const params: SaleQueryParams = {
      pageIndex: currentPage.value,
      pageSize: pageSize.value,
      customer: appliedSearch.value.customer || undefined,
      number: appliedSearch.value.number || undefined,
      startTime: appliedSearch.value.startTime ? appliedSearch.value.startTime + 'T00:00:00' : undefined,
      endTime: appliedSearch.value.endTime ? appliedSearch.value.endTime + 'T23:59:59.999999' : undefined,
      goodsName: appliedSearch.value.goods || undefined, people: appliedSearch.value.people || undefined,
      user: appliedSearch.value.user || undefined, data: appliedSearch.value.data || undefined,
      examine: appliedSearch.value.examine

    }

    const response = await saleOrderApi.getSaleList(params)

    if (sequence !== querySequence) return false
    if (response.code === 10000 && response.data) {
      serverTotal.value = Number(response.data.total || 0)
      const lastPage = Math.max(1, Math.ceil(serverTotal.value / pageSize.value))
      if (currentPage.value > lastPage) { currentPage.value = lastPage; return false }
      selected.value = []
      tableRef.value?.clearSelection?.()
      // 转换后端数据为前端表格格式
      tableData.value = (response.data.rows || []).map((item) => ({
        id: item.id, version: item.version,
        org: item.frameName || item.frame,
        frame: item.frame, customerId: item.customer,
        customer: item.customerName || item.customer,
        billTime: item.time?.replace('T', ' '),
        billNo: item.number,
        billAmount: item.total,
        realAmount: item.actual,
        receiptAmount: item.money,
        feeAmount: item.cost,
        relatedPerson: item.peopleName || item.people,
        auditStatus: Number(item.examine) === 1 ? '已审核' : '未审核',
        writeoffStatus: getWriteoffStatusText(item.nucleus),
        feeStatus: getFeeStatusText(item.cse),
        invoiceStatus: getInvoiceStatusText(item.invoice),
        checkStatus: Number(item.check) === 1 ? '已核对' : '未核对',
        maker: item.userName || item.user,
        remark: item.data,
      }))
      return true
    }
    throw new Error(response.message || '销售单加载失败')
  } catch (error) {
    if (sequence !== querySequence) return false
    tableData.value = []
    serverTotal.value = 0
    selected.value = []
    queryError.value = extractErrorMessage(error)
    return false
  } finally {
    if (sequence === querySequence) listLoading.value = false
  }
}

// 辅助函数：获取核销状态文本
function getWriteoffStatusText(status: number): string {
  const statusMap: Record<number, string> = {
    0: '未核销',
    1: '部分核销',
    2: '已核销'
  }
  return statusMap[status] || '未知'
}

// 辅助函数：获取费用状态文本
function getFeeStatusText(status: number): string {
  const statusMap: Record<number, string> = {
    0: '未结算',
    1: '部分结算',
    2: '已结算',
    3: '无需结算'
  }
  return statusMap[status] || '未知'
}

// 辅助函数：获取发票状态文本
function getInvoiceStatusText(status: number): string {
  const statusMap: Record<number, string> = {
    0: '未开具',
    1: '部分开具',
    2: '已开具',
    3: '无需开具'
  }
  return statusMap[status] || '未知'
}

type SearchFormData = {
  customer?: string | null
  number?: string
  startTime?: string
  endTime?: string
  [k: string]: any
}
const searchModel = reactive<SearchFormData>({})
const route = inject(routeLocationKey, undefined)
const { registerGrid, compact, summaryWidth } = useRegisterLayout()
const routeNumber = computed(() => route?.path === '/sales-order-report' && typeof route.query.number === 'string' ? route.query.number : '')
const appliedSearch = ref<SearchFormData>(routeNumber.value ? { number: routeNumber.value } : {})

/* 选择 */
const selected = ref<RowData[]>([])
const unposted = computed(() => selected.value.every(row => row.auditStatus === '未审核'))
const canCheck = computed(() => unposted.value && selected.value.some(row => row.checkStatus === '未核对'))
const canUncheck = computed(() => unposted.value && selected.value.some(row => row.checkStatus === '已核对'))
const canAudit = computed(() => canUncheck.value && !canCheck.value)
const canReverse = computed(() => selected.value.every(row => row.auditStatus === '已审核'))
const canDelete = computed(() => canCheck.value && !canUncheck.value)
const handleSelectionChange = (rows: RowData[]) => {
  selected.value = rows
}

/* 合计 / 分页 */
const totalBillAmount = computed(() => tableData.value.reduce((s, r) => s + Number(r.billAmount || 0), 0))
const totalRealAmount = computed(() => tableData.value.reduce((s, r) => s + Number(r.realAmount || 0), 0))
const totalReceipt = computed(() => tableData.value.reduce((s, r) => s + Number(r.receiptAmount || 0), 0))
const totalFee = computed(() => tableData.value.reduce((s, r) => s + Number(r.feeAmount || 0), 0))

const currentPage = ref(1)
const pageSize = ref(10)
const pagedData = computed(() => tableData.value)
watch(currentPage, () => { void loadSaleList() })
watch(pageSize, () => {
  if (currentPage.value !== 1) currentPage.value = 1
  else void loadSaleList()
})
const onGoodSearch = (payload: SearchFormData) => {
  appliedSearch.value = { ...payload }
  Object.assign(searchModel, payload)
  if (currentPage.value !== 1) currentPage.value = 1
  else void loadSaleList()
}
watch(routeNumber, number => {
  if (route?.path === '/sales-order-report') onGoodSearch({ number })
})

/* 刷新 */
const refreshing = ref(false)
const onRefresh = async () => {
  if (refreshing.value) return
  refreshing.value = true
  try {
    const loaded = await loadSaleList()
    if (!loaded) return
    ElMessage.success('已刷新，查询条件保持不变')
  } catch (error) {
    console.error('刷新失败:', error)
    ElMessage.error('刷新失败')
  } finally {
    refreshing.value = false
  }
}

/* 详情 */
const detailVisible = ref(false)
const currentRow = ref<Partial<RowData> | null>(null)
const openDetail = (row: RowData) => {
  currentRow.value = row
  detailVisible.value = true
}
watch(()=>route?.path==='/sales-order-report' ? route.query.sale : undefined, (sale)=>{
  if(typeof sale==='string' && sale){
    currentRow.value={id:sale}
    detailVisible.value=true
  }
},{immediate:true})
useDocumentList(detailVisible, loadSaleList, () => {
  querySequence++
  selected.value = []
  tableRef.value?.clearSelection?.()
  currentRow.value = null
}, 'sale')
/* 删除 */
const onDelete = async (row: RowData) => {
  try {
    await ElMessageBox.confirm(`确定删除单据【${row.billNo}】吗？`, '提示', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })

    // 调用删除API
    const response = await saleOrderApi.deleteSales([row.id])

    if (response.code === 10000) {
      await loadSaleList()
      ElMessage.success('删除成功')
    } else {
      ElMessage.error(response.message || '删除失败')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除失败:', error)
      ElMessage.error('删除失败，请重试')
    }
  }
}

/* 批量审核/反审核 */
const batchReviewBusy = ref(false)
async function reviewBatch(audit: boolean, target: boolean) {
  if (batchReviewBusy.value || listLoading.value) return
  const rows = [...selected.value]
  if (!rows.length || rows.some(row => !/^[0-9a-f]{64}$/.test(row.version || ''))) { ElMessage.warning('请刷新列表并重新选择要核对的销售单'); return }
  const ids = rows.map(row => row.id)
  const versions = Object.fromEntries(rows.map(row => [row.id, row.version!]))
  const sequence = querySequence
  const action = audit ? (target ? '审核' : '反审核') : (target ? '核对' : '反核对')
  const effect = audit
    ? (target ? '将扣减库存、登记应收和本单收款。' : '将撤销本单的出库、应收和收款。')
    : (target ? '核对后还需审核才会出库。' : '反核对后可继续编辑。')
  try { await ElMessageBox.confirm(`确认${action}所选 ${ids.length} 张销售单？${effect}任一单据已变化则整批取消。`, '确认销售单操作', { type: 'warning' }) } catch { return }
  if (batchReviewBusy.value || listLoading.value || sequence !== querySequence) return
  batchReviewBusy.value = true
  try {
    const response = audit ? await saleOrderApi.examineSales(ids, target, versions) : await saleOrderApi.checkSales(ids, target, versions)
    if (response.code !== 10000) throw new Error(response.message || '销售单操作失败')
    await loadSaleList(); ElMessage.success(`操作成功，共处理 ${ids.length} 张单据`)
  } catch (error) { ElMessage.error(error instanceof Error ? error.message : '操作失败，请刷新后重新核对') }
  finally { batchReviewBusy.value = false }
}

/* 批量删除 */
const onBatchDelete = async () => {
  if (selected.value.length === 0) {
    ElMessage.warning('未选择要删除的数据！')
    return
  }

  try {
    await ElMessageBox.confirm(`确定删除选中的 ${selected.value.length} 条单据吗？`, '提示', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消'
    })

    // 获取要删除的单据编号
    const ids = selected.value.map((r) => r.id)

    // 调用删除API
    const response = await saleOrderApi.deleteSales(ids)

    if (response.code === 10000) {
      await loadSaleList()

      // 清空选中项
      selected.value = []
      if (tableRef.value) {
        tableRef.value.clearSelection()
      }

      ElMessage.success(`删除成功！共删除 ${ids.length} 条单据`)
    } else {
      ElMessage.error(response.message || '删除失败')
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('批量删除失败:', error)
      ElMessage.error('删除失败，请重试')
    }
  }
}

const tableRef = ref()
onMounted(() => { void loadSaleList() })

</script>
