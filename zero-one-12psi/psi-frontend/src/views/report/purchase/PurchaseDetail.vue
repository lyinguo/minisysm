<template>
  <div class="sys area">
    <!-- 操作按钮 -->
    <div class="operation-bar">
      <div class="operation-left">
        <GoodSearch track-picker-ids
          :model-value="searchFormData"
          @update:model-value="(val) => Object.assign(searchFormData, val)"
          :config="searchConfig"
          @search="handleSearch"
          class="small-search"
        />
      </div>

      <div class="operation-right">
        <el-button type="primary" @click="handleExport" class="action-btn">
          <el-icon><Download /></el-icon>
          导出全部结果
        </el-button>
        <el-button type="info" @click="handleRefresh" class="action-btn">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </div>

    <el-divider class="custom-divider" />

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

        <!-- 供应商列 -->
        <el-table-column prop="supplierName" label="供应商" width="150">
          <template #default="scope">
            {{ scope.row.supplierName }}
          </template>
        </el-table-column>

        <!-- 单据时间 -->
        <el-table-column prop="orderDate" label="单据时间" width="120" align="center">
          <template #default="scope">
            {{ scope.row.orderDate }}
          </template>
        </el-table-column>

        <!-- 单据编号 -->
        <el-table-column prop="orderNo" label="单据编号" width="150">
          <template #default="scope">
            {{ scope.row.orderNo }}
          </template>
        </el-table-column>

        <!-- 商品名称列 -->
        <el-table-column prop="productName" label="商品名称" width="150">
          <template #default="scope">
            {{ scope.row.productName }}
          </template>
        </el-table-column>

        <el-table-column prop="auxiliaryAttr" label="辅助属性" width="120">
          <template #default="scope">
            {{ scope.row.auxiliaryAttr }}
          </template>
        </el-table-column>

        <!-- 仓库列 -->
        <el-table-column prop="warehouse" label="仓库" width="100" align="center">
          <template #default="scope">
            {{ scope.row.warehouse }}
          </template>
        </el-table-column>

        <!-- 单位 -->
        <el-table-column prop="unit" label="单位" width="80" align="center">
          <template #default="scope">
            {{ scope.row.unit }}
          </template>
        </el-table-column>

        <!-- 单价 -->
        <el-table-column prop="unitPrice" label="单价" width="100" align="right">
          <template #default="scope">
            {{ formatCurrency(scope.row.unitPrice) }}
          </template>
        </el-table-column>

        <!-- 数量 -->
        <el-table-column prop="quantity" label="数量" width="100" align="right">
          <template #default="scope">
            {{ scope.row.quantity }}
          </template>
        </el-table-column>

        <el-table-column prop="discountAmount" label="折扣额" width="100" align="right">
          <template #default="scope">
            {{ formatCurrency(scope.row.discountAmount) }}
          </template>
        </el-table-column>

        <!-- 金额 -->
        <el-table-column prop="amount" label="金额" width="120" align="right">
          <template #default="scope">
            <span :class="getAmountClass(scope.row)">
              {{ formatCurrency(scope.row.amount) }}
            </span>
          </template>
        </el-table-column>

        <!-- 税额 -->
        <el-table-column prop="taxAmount" label="税额" width="120" align="right">
          <template #default="scope">
            {{ formatCurrency(scope.row.taxAmount) }}
          </template>
        </el-table-column>

        <!-- 价税合计 -->
        <el-table-column prop="totalAmount" label="价税合计" width="120" align="right">
          <template #default="scope">
            <span :class="getTotalAmountClass(scope.row)">
              {{ formatCurrency(scope.row.totalAmount) }}
            </span>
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
            <span class="amount-label">本页采购含税额：</span>
            <span class="amount-value purchase-amount">{{
              formatCurrency(purchaseTotalAmount)
            }}</span>
          </div>
          <div class="amount-item">
            <span class="amount-label">本页退货含税额：</span>
            <span class="amount-value return-amount">{{ formatCurrency(returnTotalAmount) }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Download, Refresh } from '@element-plus/icons-vue'
import GoodSearch from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent/type'

import {
  procurementDetailFormQueryUsingGet,
  procurementDetailFormOpenApiExportUsingGet
} from '@/apis/report/purchase/caigoumingxibiao'

import type {
  ProcurementDetailFormQueryUsingGetParams,
  PageDTO9,
  ProcurementDetailFormOpenApiExportUsingGetParams
} from '@/apis/report/purchase/types'

// ===================== 1. 搜索配置 =====================
const searchConfig: GoodSearchConfig = {
  inline: true,

  showGoods: true,
  showNumber: true,
  showSupplier: true,
  showCustomer: false,
  showPeople: false,
  showBillDate: true,
  showArrivalDate: false,
  showUser: false,
  showExamine: false,
  showState: false,
  showRemark: true,
  showWarehouse: true, // 仓库选择

  customFields: [
    {
      key: 'orderType',
      type: 'select',
      label: '单据类型',
      options: [
        { label: '采购单', value: '采购单' },
        { label: '采购退货单', value: '采购退货单' }
      ]
    }
  ]
}

// 搜索表单数据
const searchFormData = reactive<SearchFormData>({
  goods: '',
  number: '',
  supplier: '',
  customer: null,
  people: null,
  user: null,
  startTime: '',
  endTime: '',
  startArrival: '',
  endArrival: '',
  examine: '',
  state: '',
  data: '',
  warehouse: '',
  orderType: ''
})

type PurchaseDetailRow = {
  id?: number | string
  orgName?: string
  supplierName?: string
  orderDate?: string
  orderNo?: string
  orderType?: string
  productName?: string
  auxiliaryAttr?: string
  warehouse?: string
  unit?: string
  unitPrice?: number
  quantity?: number
  discountAmount?: number
  amount?: number
  taxAmount?: number
  totalAmount?: number
  remark?: string
}

const tableData = ref<PurchaseDetailRow[]>([])
const total = ref(0)
// 分页
const currentPage = ref(1)
const pageSize = ref(10)
const loading = ref(false)

// ===================== 3. 工具函数 =====================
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

const getAmountClass = (row: PurchaseDetailRow) => {
  return row.orderType === '采购退货单' ? 'negative-amount' : 'positive-amount'
}

const getTotalAmountClass = (row: PurchaseDetailRow) => {
  return row.orderType === '采购退货单' ? 'negative-amount' : 'positive-amount'
}

// 把搜索条件转成后端的参数类型 ProcurementDetailFormQueryUsingGetParams
const buildSearchParams = (): Partial<ProcurementDetailFormQueryUsingGetParams> => {
  const params: Partial<ProcurementDetailFormQueryUsingGetParams> = {}

  // 供应商名称
  if (searchFormData.supplier) {
    params.supplier = searchFormData.supplierId || searchFormData.supplier as string
  }

  // 商品名称 -> name
  if (searchFormData.goods) {
    params.name = searchFormData.goods as string
  }

  // 单据编号 -> number
  if (searchFormData.number) {
    params.number = searchFormData.number as string
  }

  // 仓库 -> warehouse
  if (searchFormData.warehouse) {
    params.warehouse = searchFormData.warehouseId || searchFormData.warehouse as string
  }

  // 备注信息 -> data
  if (searchFormData.data) {
    params.data = searchFormData.data as string
  }

  if (searchFormData.startTime) {
    params.startTime = searchFormData.startTime as string
  }

  if (searchFormData.endTime) {
    params.endTime = searchFormData.endTime as string
  }

  // 单据类型 0 为采购退货单，1 为采购单
  if (searchFormData.orderType) {
    let t: 0 | 1 | undefined
    if (searchFormData.orderType === '采购退货单') t = 0
    if (searchFormData.orderType === '采购单') t = 1
    if (t !== undefined) {
      params.type = t
    }
  }

  return params
}

// ===================== 4. 调用接口获取数据 =====================
// 连续筛选或清除条件时，只展示最后一次请求的结果。
let latestQuery = 0
const fetchTableData = async () => {
  const query = ++latestQuery
  loading.value = true
  try {
    const params: ProcurementDetailFormQueryUsingGetParams = {
      pageIndex: currentPage.value,
      pageSize: pageSize.value,
      ...buildSearchParams()
    }

    const res = await procurementDetailFormQueryUsingGet({ params })

    if (query !== latestQuery) return
    // 接口适配器可能已经解包，兼容分页数据和仍带 data 的响应。
    const pageWrapper = res?.data?.data ?? (res?.data as PageDTO9 | undefined) ?? (res as PageDTO9)
    const list = pageWrapper?.rows ?? []
    const totalCount = pageWrapper?.total ?? 0

    tableData.value = list.map((item: any) => {
      const row: PurchaseDetailRow = {
        orgName: item.frame || '—',
        supplierName: item.supplier || '—',
        // 单据时间
        orderDate: item.time,
        // 单据编号
        orderNo: item.number,
        // 单据类型（文本）
        orderType: item.type === 0 ? '采购退货单' : '采购单',

        // 商品名称
        productName: item.name,
        auxiliaryAttr: item.attr,
        // 仓库
        warehouse: item.warehouse,
        // 单位
        unit: item.unit,

        // 单价
        unitPrice: item.price,
        // 数量
        quantity: item.nums,
        discountAmount: item.dsc,
        // 金额
        amount: item.total,
        // 税额
        taxAmount: item.tat,
        // 价税合计
        totalAmount: item.tpt,
        // 备注信息
        remark: item.data
      }

      return row
    })

    total.value = totalCount
  } catch (error: any) {
    if (query !== latestQuery) return
    ElMessage.error(error?.message || '获取采购明细失败')
    tableData.value = []
    total.value = 0
  } finally {
    if (query === latestQuery) loading.value = false
  }
}

// ===================== 5. 搜索 & 刷新 =====================
const handleSearch = (formData: SearchFormData) => {
  Object.assign(searchFormData, formData)
  currentPage.value = 1
  fetchTableData()
}

const handleRefresh = () => {
  fetchTableData()
}

const handleExport = async () => {
  try {
    ElMessage.info('正在导出数据...')

    // 公共查询条件（备注、日期、供应商、商品、编号、仓库、单据类型）
    const commonParams = buildSearchParams()

    const params: ProcurementDetailFormOpenApiExportUsingGetParams = {
      pageIndex: 1,
      pageSize: 99999,
      ...(commonParams as any)
    }

    const res = await procurementDetailFormOpenApiExportUsingGet({ params })
    const anyRes: any = res
    const blob: Blob = anyRes?.data ?? anyRes

    if (!(blob instanceof Blob) || !blob.size || /json|text/.test(blob.type)) {
      throw new Error('未能导出明细，请检查筛选条件后重试')
    }
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `采购明细表_${new Date().toISOString().split('T')[0]}.xlsx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)

    ElMessage.success('已导出符合条件的全部明细')
  } catch (error: any) {
    console.error('导出采购明细失败', error)
    ElMessage.error(error?.message || '导出采购明细失败')
  }
}

const purchaseTotalAmount = computed(() => {
  return tableData.value
    .filter((item) => item.orderType === '采购单')
    .reduce((sum, item) => sum + (Number(item.totalAmount) || 0), 0)
})

const returnTotalAmount = computed(() => {
  return Math.abs(
    tableData.value
      .filter((item) => item.orderType === '采购退货单')
      .reduce((sum, item) => sum + (Number(item.totalAmount) || 0), 0)
  )
})

// ===================== 8. 分页事件 =====================
const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  fetchTableData()
}

const handleCurrentChange = (page: number) => {
  currentPage.value = page
  fetchTableData()
}

// ===================== 9. 初始化
onMounted(() => {
  fetchTableData()
})
</script>

<style scoped>
.sys.area {
  position: relative;
  padding: 16px;
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
  box-sizing: border-box;
}


.operation-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 16px;
  background: white;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  margin-bottom: 0;
  min-height: 60px;
}

.operation-left {
  display: flex;
  align-items: center;
}

.operation-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.action-btn {
  display: flex;
  align-items: center;
  gap: 4px;
}

/* 小型搜索按钮样式 */
.small-search {
  :deep(.search-trigger-btn) {
    padding: 6px 12px;
    font-size: 12px;
    height: 32px;
  }
}


.custom-divider {
  margin: 8px 0;
  border-color: #e4e7ed;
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

:deep(.el-table .el-table__row) {
  cursor: pointer;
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

.amount-value:hover {
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
  border-color: #c0c4cc;
}


@media (max-width: 1200px) {
  .pagination-container {
    flex-direction: column;
    align-items: stretch;
    gap: 12px;
  }

  .pagination-left {
    justify-content: center;
  }

  .amount-summary {
    justify-content: center;
    flex-wrap: wrap;
  }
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
    padding: 12px;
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
    padding: 8px 12px;
  }

  .amount-summary {
    gap: 12px;
  }

  .amount-item {
    flex-direction: column;
    gap: 4px;
    text-align: center;
  }

  .amount-value {
    min-width: 100px;
    padding: 4px 8px;
  }

  :deep(.el-pagination) {
    justify-content: center;
  }

  :deep(.el-pagination__sizes),
  :deep(.el-pagination__jump) {
    margin-top: 8px;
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

/* 金额样式 */
/* .positive-amount {
  color: #67c23a;
  font-weight: bold;
}

.negative-amount {
  color: #f56c6c;
  font-weight: bold;
}

.purchase-amount {
  color: #67c23a;
  border-color: #67c23a !important;
  background-color: #f0f9eb !important;
}

.return-amount {
  color: #f56c6c;
  border-color: #f56c6c !important;
  background-color: #fef0f0 !important;
} */
</style>
