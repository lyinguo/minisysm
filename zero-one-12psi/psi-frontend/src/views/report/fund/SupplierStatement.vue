<template>
  <div class="supplier-statement area">
    <div class="layout">
      <!-- 使用 GoodSearchForm 组件 -->
      <GoodSearchForm 
        v-model="searchForm"
        :config="searchConfig"
        track-picker-ids
        :default-days="0"
        @search="handleSearch"
      />
      
      <!-- 操作按钮 -->
      <div class="operation-buttons">
        <el-button class="white-button" @click="handleExport">导出</el-button>
        <el-button class="white-button" @click="handleReload">刷新</el-button>
      </div>
    </div>

    <p class="statement-note">仅列已审核的业务单。退货用负数表示，已核销金额包含后续结算和退货抵扣。选择“显示明细”可查看商品。</p>

    <el-table
      ref="tableRef"
      :data="tableData"
      :empty-text="searchForm.supplier ? '没有匹配的对账记录' : '请输入供应商名称，或在更多筛选中选择供应商'"
      :key="String(showDetail) + currentPage"
      :default-expand-all="showDetail"
      :tree-props="{ children: 'node' }"
      row-key="key"
      height="100%"
      border
      v-loading="loading"
    >
      <!-- 明细模式的空�?-->
      <el-table-column v-if="showDetail" align="center" width="44px"></el-table-column>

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

      <!-- 明细模式才显示的�?-->
      <template v-if="showDetail">
        <!-- 名称 -->
        <el-table-column 
          prop="detail.name" 
          label="名称" 
          align="center" 
          width="120px"
        ></el-table-column>

        <!-- 属�?-->
        <el-table-column 
          prop="detail.attr" 
          label="属性"
          align="center" 
          width="120px"
        ></el-table-column>

        <!-- 单位 -->
        <el-table-column 
          prop="detail.unit" 
          label="单位" 
          align="center" 
          width="100px"
        ></el-table-column>

        <!-- 单价 -->
        <el-table-column 
          prop="detail.price" 
          label="单价" 
          align="center" 
          width="100px"
        >
          <template #default="{ row }">
            {{ formatNumber(row.detail?.price) }}
          </template>
        </el-table-column>

        <!-- 数量 -->
        <el-table-column 
          prop="detail.nums" 
          label="数量" 
          align="center" 
          width="100px"
        >
          <template #default="{ row }">
            {{ formatNumber(row.detail?.nums) }}
          </template>
        </el-table-column>

        <!-- 折扣�?-->
        <el-table-column 
          prop="detail.dsc" 
          label="折扣额"
          align="center" 
          width="100px"
        >
          <template #default="{ row }">
            {{ formatNumber(row.detail?.dsc) }}
          </template>
        </el-table-column>

        <!-- 金额 -->
        <el-table-column 
          prop="detail.total" 
          label="金额" 
          align="center" 
          width="100px"
        >
          <template #default="{ row }">
            {{ formatNumber(row.detail?.total) }}
          </template>
        </el-table-column>

        <!-- 税额 -->
        <el-table-column 
          prop="detail.tat" 
          label="税额" 
          align="center" 
          width="100px"
        >
          <template #default="{ row }">
            {{ formatNumber(row.detail?.tat) }}
          </template>
        </el-table-column>

        <!-- 价税合计 -->
        <el-table-column 
          prop="detail.tpt" 
          label="价税合计" 
          align="center" 
          width="100px"
        >
          <template #default="{ row }">
            {{ formatNumber(row.detail?.tpt) }}
          </template>
        </el-table-column>
      </template>

      <!-- 单据金额 -->
      <el-table-column 
        prop="total" 
        label="单据金额" 
        align="center" 
        width="100px"
      >
        <template #default="{ row }">
          {{ row.detail ? '' : formatNumber(row.total) }}
        </template>
      </el-table-column>

      <!-- 优惠金额 -->
      <el-table-column 
        prop="discount" 
        label="优惠金额" 
        align="center" 
        width="100px"
      >
        <template #default="{ row }">
          {{ row.detail ? '' : formatNumber(row.discount) }}
        </template>
      </el-table-column>

      <!-- 应付金额 -->
      <el-table-column 
        prop="actual" 
        label="应付金额" 
        align="center" 
        width="100px"
      >
        <template #default="{ row }">
          {{ row.detail ? '' : formatNumber(row.actual) }}
        </template>
      </el-table-column>

      <!-- 实付金额 -->
      <el-table-column 
        prop="money" 
        label="已核销金额"
        align="center" 
        width="100px"
      >
        <template #default="{ row }">
          {{ row.detail ? '' : formatNumber(row.money) }}
        </template>
      </el-table-column>

      <!-- 应付款余�?-->
      <el-table-column 
        prop="balance" 
        label="应付款余额"
        align="center" 
        width="100px"
      >
        <template #default="{ row }">
          {{ row.detail ? '' : formatNumber(row.balance) }}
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
    <el-pagination v-if="recordCount > pageSize" v-model:current-page="currentPage"
      :page-size="pageSize" :total="recordCount" layout="total, prev, pager, next"
      @current-change="loadData" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import type { ElTable } from 'element-plus'
import GoodSearchForm from '@/components/goodSearchConpoent'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent'
import {
  supplierStatementUsingGet,
  supplierStatementOpenApiExportUsingGet
} from '@/apis/openapi-apifox/gongyingshangduizhangdan'
import type {
  SupplierStatementUsingGetParams,
  SupplierStatementOpenApiExportUsingGetParams
} from '@/apis/openapi-apifox/types'
import { unwrapPage, downloadExportBlob } from '@/utils/reportMappers'

function mapSupplierStatementRow(item: Record<string, unknown>, index: number): TableRow {
  const details = Array.isArray(item.details) ? item.details : []
  const node: TableRow[] = details.map((d: Record<string, unknown>, i: number) => {
    const price = Number(d.price) || 0
    const nums = Number(d.nums) || 0
    return {
      key: `${index}_${i}`,
      bill: String(item.tableType ?? ''),
      frameData: { name: String(item.frame ?? '') },
      time: item.time ? String(item.time).slice(0, 10) : '',
      number: String(item.number ?? ''),
      detail: {
        name: String(d.goods ?? ''),
        attr: String(d.attr ?? ''),
        unit: String(d.unit ?? ''),
        price,
        nums,
        dsc: Number(d.dsc ?? 0),
        total: Number(d.total ?? price * nums),
        tat: Number(d.tat ?? 0),
        tpt: Number(d.tpt ?? price * nums)
      },
      total: Number(item.total) || 0,
      discount: Number(item.discountAmount) || 0,
      actual: Number(item.actual) || 0,
      money: Number(item.money) || 0,
      balance: Number(item.actual2) || 0,
      data: String(item.data ?? '')
    }
  })
  return {
    key: String(item.tableType) + '-' + String(item.number ?? index) + '-' + index,
    bill: String(item.tableType ?? ''),
    frameData: { name: String(item.frame ?? '') },
    time: item.time ? String(item.time).slice(0, 10) : '',
    number: String(item.number ?? ''),
    total: Number(item.total) || 0,
    discount: Number(item.discountAmount) || 0,
    actual: Number(item.actual) || 0,
    money: Number(item.money) || 0,
    balance: Number(item.actual2) || 0,
    data: String(item.data ?? ''),
    node: showDetail.value && node.length > 0 ? node : undefined
  }
}

function buildSearchParams(): Partial<SupplierStatementUsingGetParams> {
  const params: Partial<SupplierStatementUsingGetParams> = {}
  const form = searchForm.value
  if (form.supplier) params.name = String(form.supplierId || form.supplier).trim()
  if (form.startTime) params.beginTime = String(form.startTime)
  if (form.endTime) params.endTime = String(form.endTime)
  params.hideOrShowDetail = form.type === 1
  return params
}

/**
 * 类型定义
 */
interface FrameData {
  name: string
}

interface DetailData {
  name: string
  attr: string
  unit: string
  price: number
  nums: number
  dsc: number
  total: number
  tat: number
  tpt: number
}

interface TableRow {
  key: string
  bill: string
  frameData: FrameData
  time: string
  number: string
  detail?: DetailData
  total: number
  discount: number
  actual: number
  money: number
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
  showSupplier: true,     // 显示供应商（必选）
  showCustomer: false,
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
      label: '显示明细',
      options: [
        { label: '隐藏明细', value: 0 },
        { label: '显示明细', value: 1 }
      ]
    }
  ]
}

/**
 * 响应式数据
 */
const searchForm = ref<SearchFormData>({
  supplier: null,
  type: 0,
  startTime: '',
  endTime: ''
})

const tableData = ref<TableRow[]>([])
const loading = ref(false)
const tableRef = ref<InstanceType<typeof ElTable>>()

/**
 * 是否显示明细
 */
const showDetail = computed(() => searchForm.value.type === 1)

/**
 * 导出相关数据
 */
const exportFileName = ref('供应商对账单')

/**
 * 初始化
 */
onMounted(() => {
  // 供应商对账单需要先选择供应商才能查�?  // 所以初始化时不自动加载数据
})

const recordCount = ref(0)
const currentPage = ref(1)
const pageSize = 30
let queryVersion = 0
async function loadData() {
  const version = ++queryVersion
  if (!searchForm.value.supplier) {
    recordCount.value = 0
    tableData.value = []
    loading.value = false
    return
  }

  loading.value = true

  try {
    const params: SupplierStatementUsingGetParams = {
      pageIndex: currentPage.value,
      pageSize,
      ...buildSearchParams()
    }
    const res = await supplierStatementUsingGet({ params })
    if (version !== queryVersion) return
    const { rows, total } = unwrapPage(
      res as { code?: number; data?: { rows?: unknown[]; total?: number }; message?: string }
    )
    recordCount.value = total
    tableData.value = rows.map((item, index) =>
      mapSupplierStatementRow(item as Record<string, unknown>, index)
    )
    await nextTick()
    tableRef.value?.doLayout()
  } catch (error: unknown) {
    if (version !== queryVersion) return
    console.error('加载数据失败:', error)
    recordCount.value = 0
    tableData.value = []
    ElMessage.error(error instanceof Error ? error.message : '加载供应商对账单失败')
  } finally {
    if (version === queryVersion) loading.value = false
  }
}

/**
 * 处理搜索
 */
function handleSearch(formData: SearchFormData) {
  currentPage.value = 1
  searchForm.value = formData
  loadData()
}

/**
 * 导出数据
 */
async function handleExport() {
  if (!searchForm.value.supplier) {
    ElMessage.warning('请选择供应商后导出!')
    return
  }
  try {
    ElMessage.info('正在导出供应商对账单…')
    const params: SupplierStatementOpenApiExportUsingGetParams = {
      pageIndex: 1,
      pageSize: 99999,
      ...buildSearchParams()
    }
    const res = await supplierStatementOpenApiExportUsingGet({ params })
    downloadExportBlob(res, `${exportFileName.value}_${getCurrentDate()}.xlsx`)
    ElMessage.success('已导出对账单和商品明细')
  } catch (error: unknown) {
    console.error('导出失败:', error)
    ElMessage.error(error instanceof Error ? error.message : '导出失败，请稍后重试')
  }
}

function handleReload() {
  loadData()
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
  if (value === undefined || value === null) return '-'
  return value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
}
</script>

<style scoped lang="scss">
.statement-note {
  margin: 8px 0;
  line-height: 1.6;
  color: var(--el-text-color-regular);
  font-size: 13px;
}
.el-pagination { justify-content: flex-end; margin-top: 10px; }
.el-table { min-height: 220px; flex: 1; }
.supplier-statement {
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
</style>

