<template>
  <div class="other-receipt-detail area">
    <div class="layout">
      <!-- 使用 GoodSearchForm 组件 -->
      <GoodSearchForm
        v-model="searchForm"
        :config="searchConfig"
        :default-days="0"
        @search="handleSearch"
      />

      <!-- 操作按钮 -->
      <div class="operation-buttons">
        <el-button class="white-button" @click="handleExport">导出</el-button>
        <el-button class="white-button" @click="handleReload">刷新</el-button>
      </div>
    </div>

    <p class="report-note">只看已审核的收支明细。同一张单据有多个类别时，按每行金额分别列出。</p>

    <el-table
      :data="tableData"
      height="calc(100% - 90px)"
      border
      v-loading="loading"
    >
      <!-- 单据类型 -->
      <el-table-column
        prop="name"
        label="单据类型"
        align="center"
        width="120px"
      ></el-table-column>

      <!-- 所属组织 -->
      <el-table-column
        prop="class.frameData.name"
        label="所属组织"
        align="center"
        width="120px"
      ></el-table-column>

      <!-- 往来单位 -->
      <el-table-column
        prop="current.name"
        label="往来单位"
        align="center"
        width="160px"
      ></el-table-column>

      <!-- 单据时间 -->
      <el-table-column
        prop="class.time"
        label="单据时间"
        align="center"
        width="120px"
      ></el-table-column>

      <!-- 单据编号 -->
      <el-table-column
        prop="class.number"
        label="单据编号"
        align="center"
        min-width="205px"
      ></el-table-column>

      <!-- 收支类别 -->
      <el-table-column
        prop="info.ietData.name"
        label="收支类别"
        align="center"
        width="120px"
      ></el-table-column>

      <!-- 收入 -->
      <el-table-column
        prop="in"
        label="收入"
        align="center"
        min-width="120px"
      >
        <template #default="{ row }">
          {{ formatNumber(row.in) }}
        </template>
      </el-table-column>

      <!-- 支出 -->
      <el-table-column
        prop="out"
        label="支出"
        align="center"
        min-width="120px"
      >
        <template #default="{ row }">
          {{ formatNumber(row.out) }}
        </template>
      </el-table-column>

      <!-- 结算账户 -->
      <el-table-column
        prop="class.accountData.name"
        label="结算账户"
        align="center"
        width="120px"
      ></el-table-column>

      <!-- 备注信息 -->
      <el-table-column
        prop="class.data"
        label="备注信息"
        align="center"
        width="200px"
      ></el-table-column>
    </el-table>

    <el-pagination
      class="tablePagination"
      v-model:current-page="pagination.pageIndex"
      v-model:page-size="pagination.pageSize"
      :total="pagination.total"
      :page-sizes="[30, 60, 90, 150, 300]"
      :pager-count="5"
      layout="prev, pager, next, jumper, sizes, total"
      @size-change="handlePageSizeChange"
      @current-change="handlePageChange"
    >
    </el-pagination>

    <!-- 底部统计信息 -->
    <div class="page-status">
      <span class="status-item income">本页收入 {{ formatNumber(totalIncome) }}</span>
      <span class="status-item expense">本页支出 {{ formatNumber(totalExpense) }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import GoodSearchForm from '@/components/goodSearchConpoent'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent'
import {
  otherIncomeExpenditureQueryUsingGet,
  otherIncomeExpenditureOpenApiExportUsingGet
} from '@/apis/openapi-apifox/qitashouzhimingxibiao'
import type {
  OtherIncomeExpenditureQueryUsingGetParams,
  OtherIncomeExpenditureOpenApiExportUsingGetParams
} from '@/apis/openapi-apifox/types'
import { unwrapPage, downloadExportBlob } from '@/utils/reportMappers'

function mapOtherReceiptRow(item: Record<string, unknown>): TableRow {
  return {
    name: String(item.documentType ?? ''),
    class: {
      frameData: { name: String(item.frame ?? '') },
      time: item.dateTime ? String(item.dateTime).slice(0, 10) : '',
      number: String(item.documentNumber ?? ''),
      accountData: { name: String(item.settlementAccount ?? '') },
      data: String(item.remark ?? '')
    },
    current: { name: String(item.counterparty ?? '') },
    info: { ietData: { name: String(item.category ?? '') } },
    in: Number(item.income) || 0,
    out: Number(item.expenditure) || 0
  }
}

function buildSearchParams(): Partial<OtherIncomeExpenditureQueryUsingGetParams> {
  const params: Partial<OtherIncomeExpenditureQueryUsingGetParams> = {}
  const form = searchForm.value
  if (form.mold && Array.isArray(form.mold) && form.mold.length) {
    params.documentType = String(form.mold[0])
  } else if (form.mold) {
    params.documentType = String(form.mold)
  }
  if (form.number) params.documentNumber = String(form.number)
  if (form.startTime) params.startTime = String(form.startTime)
  if (form.endTime) params.endTime = String(form.endTime)
  if (form.iet) params.category = String(form.iet)
  if (form.account) params.settlementAccount = String(form.account)
  if (form.data) params.remark = String(form.data)
  return params
}

/**
 * 类型定义
 */
interface FrameData {
  name: string
}

interface AccountData {
  name: string
}

interface ClassData {
  frameData: FrameData
  time: string
  number: string
  accountData: AccountData
  data: string
}

interface IetData {
  name: string
}

interface InfoData {
  ietData: IetData
}

interface Current {
  name: string
}

interface TableRow {
  name: string
  class: ClassData
  current: Current
  info: InfoData
  in: number
  out: number
}

/**
 * 搜索配置
 */
const searchConfig: GoodSearchConfig = {
  showGoods: false,
  showNumber: true,       // 显示单据编号
  showSupplier: false,
  showCustomer: false,
  showWarehouse: false,
  showAccount: true,      // 显示资金账户
  showBillDate: true,     // 显示单据日期范围
  showArrivalDate: false,
  showUser: false,
  showPeople: false,
  showExamine: false,
  showState: false,
  showRemark: true,       // 显示备注信息
  customFields: [
    {
      key: 'mold',
      type: 'select',
      label: '单据类型',
      options: [
        { label: '其他收入单', value: 'ice' },
        { label: '其他支出单', value: 'oce' }
      ]
    },
    {
      key: 'iet',
      type: 'input',
      label: '请输入收支类别'
    }
  ]
}

/**
 * 响应式数据
 */
const searchForm = ref<SearchFormData>({
  mold: '',
  number: '',
  startTime: '',
  endTime: '',
  iet: null,
  account: null,
  data: ''
})

const tableData = ref<TableRow[]>([])
const loading = ref(false)

const pagination = reactive({
  pageIndex: 1,
  pageSize: 30,
  total: 0
})

/**
 * 计算本页收入 */
const totalIncome = computed(() => {
  return tableData.value.reduce((sum, row) => sum + (row.in || 0), 0)
})

/**
 * 计算本页支出 */
const totalExpense = computed(() => {
  return tableData.value.reduce((sum, row) => sum + (row.out || 0), 0)
})

/**
 * 导出相关数据
 */
const exportFileName = ref('其他收支明细表')

/**
 * 初始化
 */
onMounted(() => {
  loadData(1)
})

let requestId = 0
async function loadData(page?: number) {
  const id = ++requestId
  if (page !== undefined) {
    pagination.pageIndex = page
  }

  loading.value = true

  try {
    const params: OtherIncomeExpenditureQueryUsingGetParams = {
      pageIndex: pagination.pageIndex,
      pageSize: pagination.pageSize,
      ...buildSearchParams()
    }
    const res = await otherIncomeExpenditureQueryUsingGet({ params })
    if (id !== requestId) return
    const { rows, total } = unwrapPage(
      res as { code?: number; data?: { rows?: unknown[]; total?: number }; message?: string }
    )
    tableData.value = rows.map((item) => mapOtherReceiptRow(item as Record<string, unknown>))
    pagination.total = total
  } catch (error: unknown) {
    if (id !== requestId) return
    console.error('加载数据失败:', error)
    tableData.value = []
    pagination.total = 0
    ElMessage.error(error instanceof Error ? error.message : '加载其他收支明细失败')
  } finally {
    if (id === requestId) loading.value = false
  }
}

/**
 * 处理搜索
 */
function handleSearch(formData: SearchFormData) {
  searchForm.value = formData
  loadData(1)
}

/**
 * 处理页码变化
 */
function handlePageChange(page: number) {
  loadData(page)
}

/**
 * 处理每页条数变化
 */
function handlePageSizeChange() {
  loadData(1)
}

/**
 * 导出数据
 */
async function handleExport() {
  try {
    ElMessage.info('正在导出其他收支明细表…')
    const params: OtherIncomeExpenditureOpenApiExportUsingGetParams = {
      pageIndex: 1,
      pageSize: pagination.pageSize,
      ...buildSearchParams()
    }
    const res = await otherIncomeExpenditureOpenApiExportUsingGet({ params })
    downloadExportBlob(res, `${exportFileName.value}_${getCurrentDate()}.xlsx`)
    ElMessage.success('报表已导出')
  } catch (error: unknown) {
    console.error('导出失败:', error)
    ElMessage.error(error instanceof Error ? error.message : '导出失败，请稍后重试')
  }
}

/**
 * 刷新页面
 */
function handleReload() {
  loadData(1)
}

/**
 * 获取当前日期
 */
function getCurrentDate(): string {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

/**
 * 格式化数字
 */
function formatNumber(value: number | undefined | null, showZero = false): string {
  if (value === undefined || value === null || (!showZero && value === 0)) return '-'
  return value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
}
</script>

<style scoped lang="scss">
.report-note {
  margin: 10px 0;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

.other-receipt-detail {
  height: 100%;
  display: flex;
  flex-direction: column;

  .layout {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    justify-content: space-between;
    align-items: center;
  }

  .operation-buttons {
    display: flex;
    align-items: center;
    gap: 8px;

    .white-button {
      background-color: #ffffff;
      border-color: #dcdfe6;
      color: #606266;

      &:hover {
        background-color: #f5f7fa;
        border-color: #c0c4cc;
        color: #409eff;
      }

      &:active {
        background-color: #ecf5ff;
        border-color: #409eff;
        color: #409eff;
      }
    }
  }

  .page-status {
    margin-top: 10px;
    padding: 10px;
    background-color: #f5f7fa;
    border-radius: 4px;
    display: flex;
    gap: 30px;
    justify-content: center;
    font-size: 14px;
    color: #606266;

    .status-item {
      font-weight: 500;

      &.income {
        color: #67c23a;
      }

      &.expense {
        color: #f56c6c;
      }
    }
  }
}

.area {
  padding: 20px;
  box-sizing: border-box;
}

.tablePagination {
  margin-top: 10px;
  display: flex;
  justify-content: flex-end;
}
</style>

