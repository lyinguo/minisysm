<template>
  <div class="receivable-detail area">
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

    <el-divider></el-divider>

    <el-table
      :data="tableData"
      :tree-props="{ children: 'node' }"
      row-key="key"
      height="calc(100% - 90px)"
      border
      v-loading="loading"
    >
      <!-- 空列 -->
      <el-table-column align="center" width="44px"></el-table-column>

      <!-- 客户 -->
      <el-table-column 
        prop="name" 
        label="客户" 
        align="center" 
        width="120px"
      ></el-table-column>

      <!-- 单据类型 -->
      <el-table-column 
        prop="bill" 
        label="单据类型" 
        align="center" 
        width="120px"
      ></el-table-column>

      <!-- 所属组�?-->
      <el-table-column 
        prop="frameData.name" 
        label="所属组织"
        align="center" 
        width="120px"
      ></el-table-column>

      <!-- 单据时间 -->
      <el-table-column 
        prop="time" 
        label="单据时间" 
        align="center" 
        width="120px"
      ></el-table-column>

      <!-- 单据编号 -->
      <el-table-column 
        prop="number" 
        label="单据编号" 
        align="center" 
        width="180px"
      ></el-table-column>

      <!-- 增加应收�?-->
      <el-table-column 
        prop="cw" 
        label="增加应收款"
        align="center" 
        width="100px"
      >
        <template #default="{ row }">
          {{ formatNumber(row.cw) }}
        </template>
      </el-table-column>

      <!-- 增加预收�?-->
      <el-table-column 
        prop="pia" 
        label="增加预收款"
        align="center" 
        width="100px"
      >
        <template #default="{ row }">
          {{ formatNumber(row.pia) }}
        </template>
      </el-table-column>

      <!-- 应收款余�?-->
      <el-table-column 
        prop="balance" 
        label="应收款余额"
        align="center" 
        width="100px"
      >
        <template #default="{ row }">
          {{ formatNumber(row.balance) }}
        </template>
      </el-table-column>

      <!-- 备注 -->
      <el-table-column 
        prop="data" 
        label="备注" 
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
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import GoodSearchForm from '@/components/goodSearchConpoent'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent'
import {
  detailedAccountReceivableStatementUsingGet,
  detailedAccountReceivableStatementOpenApiExportUsingGet
} from '@/apis/openapi-apifox/yingshoukuanmingxibiao'
import type {
  DetailedAccountReceivableStatementUsingGetParams,
  DetailedAccountReceivableStatementOpenApiExportUsingGetParams
} from '@/apis/openapi-apifox/types'
import { unwrapPage, downloadExportBlob } from '@/utils/reportMappers'

function mapReceivableRow(item: Record<string, unknown>, index: number): TableRow {
  return {
    key: String(item.number ?? index),
    name: String(item.customer ?? ''),
    bill: String(item.type ?? ''),
    frameData: { name: String(item.frame ?? '') },
    time: item.time ? String(item.time).slice(0, 10) : '',
    number: String(item.number ?? ''),
    cw: Number(item.increaseAccountsReceivable) || 0,
    pia: Number(item.increaseAdvanceReceipts) || 0,
    balance: Number(item.balance) || 0,
    data: String(item.data ?? '')
  }
}

function buildSearchParams(): Partial<DetailedAccountReceivableStatementUsingGetParams> {
  const params: Partial<DetailedAccountReceivableStatementUsingGetParams> = {}
  const form = searchForm.value
  if (form.customer) params.customer = String(form.customer)
  if (form.startTime) params.startTime = String(form.startTime)
  if (form.endTime) params.endTime = String(form.endTime)
  if (form.type !== undefined && form.type !== null && form.type !== '') {
    params.category = String(form.type)
  }
  return params
}

/**
 * 类型定义
 */
interface FrameData {
  name: string
}

interface TableRow {
  key: string
  name: string
  bill: string
  frameData: FrameData
  time: string
  number: string
  cw: number
  pia: number
  balance: number
  data: string
  node?: TableRow[]  // 树形结构的子节点
}

/**
 * 搜索配置
 */
const searchConfig: GoodSearchConfig = {
  showGoods: false,
  showNumber: false,
  showSupplier: false,
  showCustomer: true,     // 显示客户
  showWarehouse: false,
  showAccount: false,
  showBillDate: true,     // 显示单据日期范围
  showArrivalDate: false,
  showUser: false,
  showPeople: false,
  showExamine: false,
  showState: false,
  showRemark: false,
  customFields: [
    {
      key: 'type',
      type: 'select',
      label: '数据类型',
      options: [
        { label: '全部客户', value: 0 },
        { label: '欠款客户', value: 1 }
      ]
    }
  ]
}

/**
 * 响应式数据
 */
const searchForm = ref<SearchFormData>({
  customer: null,
  type: 0,
  startTime: '',
  endTime: ''
})

const tableData = ref<TableRow[]>([])
const loading = ref(false)

const pagination = reactive({
  pageIndex: 1,
  pageSize: 30,
  total: 0
})

/**
 * 导出相关数据
 */
const exportFileName = ref('应收款明细表')
const exportDataList = computed(() => {
  const flattenData = (rows: TableRow[], level = 0): any[] => {
    const result: any[] = []
    rows.forEach(row => {
      result.push({
        '客户': level > 0 ? `${'  '.repeat(level)}${row.name}` : row.name,
        '单据类型': row.bill || '',
        '所属组织': row.frameData?.name || '',
        '单据时间': row.time || '',
        '单据编号': row.number || '',
        '增加应收款': row.cw || 0,
        '增加预收款': row.pia || 0,
        '应收款余额': row.balance || 0,
        '备注': row.data || ''
      })
      if (row.node && row.node.length > 0) {
        result.push(...flattenData(row.node, level + 1))
      }
    })
    return result
  }
  return flattenData(tableData.value)
})

/**
 * 初始化
 */
onMounted(() => {
  loadData(1)
})

async function loadData(page?: number) {
  if (page !== undefined) {
    pagination.pageIndex = page
  }

  loading.value = true

  try {
    const params: DetailedAccountReceivableStatementUsingGetParams = {
      pageIndex: pagination.pageIndex,
      pageSize: pagination.pageSize,
      ...buildSearchParams()
    }
    const res = await detailedAccountReceivableStatementUsingGet({ params })
    const { rows, total } = unwrapPage(
      res as { code?: number; data?: { rows?: unknown[]; total?: number }; message?: string }
    )
    tableData.value = rows.map((item, index) =>
      mapReceivableRow(item as Record<string, unknown>, index)
    )
    pagination.total = total
  } catch (error: unknown) {
    console.error('加载数据失败:', error)
    tableData.value = []
    pagination.total = 0
    ElMessage.error(error instanceof Error ? error.message : '加载应收款明细失败')
  } finally {
    loading.value = false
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
    ElMessage.info('正在导出应收款明细表...')
    const params: DetailedAccountReceivableStatementOpenApiExportUsingGetParams = {
      pageIndex: 1,
      pageSize: 99999,
      ...buildSearchParams()
    }
    const res = await detailedAccountReceivableStatementOpenApiExportUsingGet({ params })
    downloadExportBlob(res, `${exportFileName.value}_${getCurrentDate()}.xlsx`)
    ElMessage.success('工作表已下载')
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
  ElMessage.success('数据已刷新')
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
function formatNumber(value: number | undefined | null): string {
  if (value === undefined || value === null || value === 0) return '-'
  return value.toFixed(2)
}
</script>

<style scoped lang="scss">
.receivable-detail {
  height: 100%;
  display: flex;
  flex-direction: column;

  .layout {
    display: flex;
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

  // 树形表格样式 - 二级行背景色
  :deep(.el-table__row--level-1) {
    background: #fcfcfc;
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

