<template>
  <div class="sys area">
    <!-- 操作按钮 -->
    <div class="operation-bar">
      <div class="operation-left">
        <GoodSearch
          v-model="goodSearchForm"
          :config="goodSearchConfig"
          :default-days="0"
          track-picker-ids
          @search="handleSearch"
          class="good-search-custom"
        />
      </div>

      <div class="operation-right">
        <el-button type="primary" @click="handleExport" class="action-btn">
          <el-icon><Download /></el-icon>
          导出
        </el-button>
        <el-button type="info" @click="handleRefresh" class="action-btn">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </div>

    <p class="report-note">只看已审核单据。已收含后续核销，退货和退款以负数冲减。</p>

    <!-- 表格区域 - 占据主要空间 -->
    <div class="table-container">
      <el-table :data="tableData" style="width: 100%" v-loading="loading" border class="grid-table">

        <el-table-column prop="orderType" label="单据类型" width="120" align="center">
          <template #default="scope">
            {{ scope.row.orderType }}
          </template>
        </el-table-column>

        <!-- 所属组织列 -->
        <el-table-column prop="orgName" label="所属组织" width="120" align="center">
          <template #default="scope">
            {{ scope.row.orgName }}
          </template>
        </el-table-column>

        <el-table-column prop="customerName" label="客户" width="150">
          <template #default="scope">
            {{ scope.row.customerName }}
          </template>
        </el-table-column>

        <!-- 单据时间 -->
        <el-table-column prop="orderDate" label="单据时间" width="120" align="center">
          <template #default="scope">
            {{ scope.row.orderDate }}
          </template>
        </el-table-column>

        <!-- 单据编号 -->
        <el-table-column prop="orderNo" label="单据编号" min-width="205">
          <template #default="scope">
            {{ scope.row.orderNo }}
          </template>
        </el-table-column>

        <!-- 单据金额 -->
        <el-table-column prop="orderAmount" label="单据金额" width="120" align="right">
          <template #default="scope">
            <span :class="getAmountClass(scope.row)">
              {{ formatCurrency(scope.row.orderAmount) }}
            </span>
          </template>
        </el-table-column>

        <!-- 实际金额 -->
        <el-table-column prop="actualAmount" label="实际金额" width="120" align="right">
          <template #default="scope">
            <span :class="getAmountClass(scope.row)">
              {{ formatCurrency(scope.row.actualAmount) }}
            </span>
          </template>
        </el-table-column>

        <!-- 单据收款 -->
        <el-table-column prop="receivedAmount" label="已收 / 退款" width="120" align="right">
          <template #default="scope">
            {{ formatCurrency(scope.row.receivedAmount) }}
          </template>
        </el-table-column>

        <el-table-column prop="receivableBalance" label="应收款余额" width="130" align="right">
          <template #default="scope">
            <span class="receivable-balance">
              {{ formatCurrency(scope.row.receivableBalance) }}
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="receiptRate" label="收款率" width="100" align="center">
          <template #default="scope">
            {{ scope.row.receiptRate }}%
          </template>
        </el-table-column>

        <el-table-column prop="writeOffStatus" label="核销状态" width="120" align="center">
          <template #default="scope">
            {{ scope.row.writeOffStatus }}
          </template>
        </el-table-column>

        <!-- 备注信息 -->
        <el-table-column prop="remark" label="备注信息" min-width="150">
          <template #default="scope">
            {{ scope.row.remark }}
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页区域和金额统计 -->
      <div class="pagination-container">
        <div class="pagination-left">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 30, 50]"
            :total="total"
            layout="total, sizes, prev, pager, next, jumper"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
        <div class="amount-summary">
          <div class="amount-item">
            <span class="amount-label">本页应收余额</span>
            <span class="amount-value receivable-amount">{{
              formatCurrency(receivableTotalBalance)
            }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Download, Refresh } from '@element-plus/icons-vue'
import GoodSearch from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent/type'

import {
  salesReceiptUsingGet,
  salesReceiptOpenApiExportUsingGet
} from '@/apis/report/sales/xiaoshoushoukuanbiao'
import type {
  SalesReceiptUsingGetParams,
  SalesReceiptOpenApiExportUsingGetParams,
  Pinyin_14
} from '@/apis/report/sales/types'

import { downloadExportBlob, unwrapPage } from '@/utils/reportMappers'

const goodSearchConfig = ref<GoodSearchConfig>({
  inline: true, // 内联模式
  showGoods: false,
  showNumber: true, // 单据编号
  showSupplier: false,
  showCustomer: true, // 客户
  showPeople: false,
  showBillDate: true, // 单据日期
  showArrivalDate: false,
  showUser: false,
  showExamine: false,
  showState: false,
  showRemark: false,
  customFields: [
    {
      key: 'orderType',
      type: 'select',
      label: '单据类型',
      options: [
        { label: '销售单', value: '销售单' },
        { label: '销售退货单', value: '销售退货单' }
      ]
    },
    {
      key: 'writeOffStatus',
      type: 'select',
      label: '核销状态',
      options: [
        { label: '未核销', value: '未核销' },
        { label: '部分核销', value: '部分核销' },
        { label: '已核销', value: '已核销' }
      ]
    }
  ]
})

// GoodSearch 双向绑定的数据
const goodSearchForm = ref<SearchFormData>({
  customer: null,
  number: '',
  startTime: '',
  endTime: '',
  orderType: '',
  writeOffStatus: ''
})

const tableData = ref<SalesReceiptRow[]>([])
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)
const loading = ref(false)

const formatCurrency = (value: number | string | null | undefined) => {
  const num = Number(value) || 0
  return (
    '¥' +
    num.toLocaleString('zh-CN', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 4
    })
  )
}

const getAmountClass = (row: SalesReceiptRow) => {
  return row.orderType === '销售退货单' ? 'negative-amount' : 'positive-amount'
}

const receivableTotalBalance = computed(() => {
  return tableData.value.reduce((sum, item) => sum + (Number(item.receivableBalance) || 0), 0)
})

const buildSearchParams = (): Partial<SalesReceiptUsingGetParams> => {
  const params: Partial<SalesReceiptUsingGetParams> = {}
  const form = goodSearchForm.value

  // 客户
  if (form.customer) {
    params.customer = String(form.customerId || form.customer)
  }

  // 单据编号
  if (form.number) {
    params.number = form.number as string
  }

  if (form.startTime) {
    params.begintime = form.startTime as string
  }
  if (form.endTime) {
    params.endtime = form.endTime as string
  }

  // 单据类型
  if (form.orderType) {
    params.type = form.orderType as string
  }

  if (form.writeOffStatus) {
    let nucleus: 0 | 1 | 2 | undefined
    if (form.writeOffStatus === '未核销') nucleus = 0
    else if (form.writeOffStatus === '部分核销') nucleus = 1
    else if (form.writeOffStatus === '已核销') nucleus = 2

    if (nucleus !== undefined) {
      params.nucleus = nucleus
    }
  }

  return params
}

type SalesReceiptRow = ReturnType<typeof mapBackendRowToItem>

function mapBackendRowToItem(item: Pinyin_14) {
  const nucleus = item.nucleus as 0 | 1 | 2 | undefined
  let writeOffStatus = ''
  if (nucleus === 0) writeOffStatus = '未核销'
  else if (nucleus === 1) writeOffStatus = '部分核销'
  else if (nucleus === 2) writeOffStatus = '已核销'

  return {
    orderType: item.type ?? '',
    orgName: item.frame ?? '',
    customerName: item.customer ?? '',
    orderDate: item.time?.slice(0, 10) ?? '',
    orderNo: item.number ?? '',
    orderAmount: item.total ?? 0,
    actualAmount: item.actual ?? 0,
    receivedAmount: item.invoiceCollection ?? 0,
    receivableBalance: item.accountsReceivableBalance ?? 0,
    receiptRate: item.collectionRate ?? 0,
    writeOffStatus,
    remark: item.data ?? ''
  }
}

// 连续筛选或翻页时，较早的请求可能更晚返回。
let requestId = 0
const fetchTableData = async () => {
  const id = ++requestId
  loading.value = true
  try {
    const params: SalesReceiptUsingGetParams = {
      pageIndex: currentPage.value,
      pageSize: pageSize.value,
      ...buildSearchParams()
    }

    const res = await salesReceiptUsingGet({ params })
    if (id !== requestId) return
    const { rows, total: count } = unwrapPage(res as { code?: number; data?: { rows?: Pinyin_14[]; total?: number }; message?: string })
    tableData.value = rows.map(item => mapBackendRowToItem(item as Pinyin_14))
    total.value = count
  } catch (error: any) {
    if (id !== requestId) return
    console.error('获取销售收款表失败', error)
    ElMessage.error(error?.message || '获取销售收款表失败')
    tableData.value = []
    total.value = 0
  } finally {
    if (id === requestId) loading.value = false
  }
}

const handleSearch = (formData: SearchFormData) => {
  goodSearchForm.value = formData
  currentPage.value = 1
  return fetchTableData()
}

const handleRefresh = async () => {
  currentPage.value = 1
  await fetchTableData()
}

const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  return fetchTableData()
}

const handleCurrentChange = (page: number) => {
  currentPage.value = page
  return fetchTableData()
}

const handleExport = async () => {
  try {
    ElMessage.info('正在导出数据...')

    const commonParams = buildSearchParams()
    const params: SalesReceiptOpenApiExportUsingGetParams = {
        pageIndex: 1,
      pageSize: pageSize.value,
      ...commonParams
    }

    const res = await salesReceiptOpenApiExportUsingGet({ params })
    downloadExportBlob(res, `销售收款表_${new Date().toISOString().split('T')[0]}.xlsx`)
    ElMessage.success('销售收款表已导出')
  } catch (error: any) {
    console.error('导出销售收款表失败', error)
    ElMessage.error(error?.message || '导出销售收款表失败')
  }
}

onMounted(() => {
  fetchTableData()
})
</script>

<style scoped>
.sys.area {
  position: relative;
  padding: 16px;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
}

.operation-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  background: white;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  margin-bottom: 0;
}

.operation-left,
.operation-right {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 16px;
}

.operation-left {
  flex: 1;
  min-width: 0;
}

.operation-right {
  flex: none;
}

.action-btn {
  display: flex;
  align-items: center;
  gap: 4px;
}

.report-note {
  margin: 10px 0;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

/* 表格容器 - 占据剩余空间 */
.table-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: white;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

/* 表格样式 */
:deep(.el-table) {
  flex: 1;
}


/* 网状表格样式 */
:deep(.grid-table) {
  border: 1px solid #ebeef5;
}

:deep(.grid-table .el-table__header-wrapper) {
  border-bottom: 1px solid #ebeef5;
}

:deep(.grid-table .el-table__cell) {
  border-right: 1px solid #ebeef5;
}

:deep(.grid-table .el-table__row) {
  border-bottom: 1px solid #ebeef5;
}

/* 金额样式 */
.positive-amount {
  color: var(--el-text-color-primary);
  font-weight: 600;
}

.negative-amount {
  color: #f56c6c;
  font-weight: 600;
}

.receivable-balance {
  color: var(--el-text-color-primary);
  font-weight: 600;
}

/* 分页容器样式 */
.pagination-container {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  border-top: 1px solid #ebeef5;
  background: #fafafa;
  flex-wrap: wrap;
  gap: 16px;
}

.amount-summary {
  display: flex;
  gap: 20px;
  align-items: center;
}

.amount-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.amount-label {
  font-size: 14px;
  color: #606266;
  font-weight: 500;
  white-space: nowrap;
}

.amount-value {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  padding: 5px 12px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  background-color: #ffffff;
  min-width: 120px;
  text-align: center;
  display: inline-block;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.04);
  transition: all 0.3s ease;
}

/* .receivable-amount {
  color: #e6a23c;
  border-color: #e6a23c;
  background-color: #fdf6ec;
} */

.amount-value:hover {
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  border-color: #c0c4cc;
}

/* GoodSearch 组件样式调整 */
:deep(.good-search-custom .el-button) {
  display: flex;
  align-items: center;
  gap: 4px;
}

@media (max-width: 768px) {
  .sys.area {
    padding: 8px;
    height: 100%;
  }

  .operation-bar {
    flex-direction: column;
    gap: 12px;
    align-items: stretch;
  }

  .operation-left,
  .operation-right {
    justify-content: center;
  }

  .operation-left {
    border-bottom: 1px solid #e4e7ed;
    padding-bottom: 12px;
  }

  .pagination-container {
    flex-direction: column;
    align-items: stretch;
    gap: 12px;
  }

  .amount-summary {
    justify-content: center;
  }
}

:deep(.el-table__body-wrapper)::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

:deep(.el-table__body-wrapper)::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 3px;
}

:deep(.el-table__body-wrapper)::-webkit-scrollbar-thumb {
  background: #c1c1c1;
  border-radius: 3px;
}

:deep(.el-table__body-wrapper)::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}
</style>
