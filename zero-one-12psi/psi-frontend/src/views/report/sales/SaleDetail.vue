<template>
  <div class="sys area">
    <!-- 操作按钮 -->
    <div class="operation-bar">
      <div class="operation-left">
        <!-- 搜索按钮 - 使用GoodSearch组件 -->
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

    <PostedDetailTable kind="销售" :rows="tableData" :total="total" :loading="loading"
      :page="currentPage" :size="pageSize" @page="handleCurrentChange" @size="handleSizeChange" />
  </div>
</template>

<script setup lang="ts">
import PostedDetailTable from '../PostedDetailTable.vue'
import { reactive, ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Download, Refresh } from '@element-plus/icons-vue'
import GoodSearch from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent/type'

import {
  salesDetailFormQueryUsingGet,
  salesDetailFormOpenApiExportUsingGet
} from '@/apis/report/sales/xiaoshoumingxibiao'
import type {
  SalesDetailFormQueryUsingGetParams,
  SalesDetailFormOpenApiExportUsingGetParams,
  PageDTO14
} from '@/apis/report/sales/types'

// ====================== 1. 类型定义 ======================

interface SalesDetailRow {
  id?: number | string
  unitType: string
  orgName: string
  customerName: string
  orderDate: string
  orderNo: string
  orderType: '销售单' | '销售退货单'
  productName: string
  auxiliaryAttr: string
  warehouse: string
  unit: string
  unitPrice: number
  quantity: number
  discountAmount: number
  amount: number
  taxAmount: number
  totalAmount: number
  remark: string
}

// 后端 type(0/1) -> 前端表格里的中文单据类型
// 0 = 销售退货单, 1 = 销售单
const mapTypeToOrderType = (type: number | null | undefined): '销售单' | '销售退货单' => {
  if (type === 0) return '销售退货单'
  if (type === 1) return '销售单'
  // 兜底：如果后端给了别的值，就当普通销售单
  return '销售单'
}

const mapOrderTypeToType = (orderType?: string): 0 | 1 | undefined => {
  if (orderType === '销售退货单') return 0
  if (orderType === '销售单') return 1
  return undefined
}

// ====================== 2. GoodSearch 配置 ======================

const searchConfig: GoodSearchConfig = {
  inline: true,

  showGoods: true,
  showNumber: true,
  showSupplier: false,
  showCustomer: true,
  showPeople: false,
  showBillDate: true,
  showArrivalDate: false,
  showUser: false,
  showExamine: false,
  showState: false,
  showRemark: true,
  showWarehouse: true,

  customFields: [
    {
      key: 'orderType',
      type: 'select',
      label: '单据类型',
      options: [
        { label: '销售单', value: '销售单' },
        { label: '销售退货单', value: '销售退货单' }
      ]
    }
  ]
}

const getDefaultSearchFormData = (): SearchFormData => ({
  goods: '',
  number: '',
  supplier: '',
  customer: '',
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

const searchFormData = reactive<SearchFormData>(getDefaultSearchFormData())

// ====================== 3. 表格 & 分页状态
// ======================

const tableData = ref<SalesDetailRow[]>([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)
const loading = ref(false)

// ====================== 4. 构造查询参数 & 数据映射 ======================

// 从搜索表单构建后端查询参数
const buildQueryParams = (): Partial<SalesDetailFormQueryUsingGetParams> => {
  const params: Partial<SalesDetailFormQueryUsingGetParams> = {}

  // 客户：GoodSearch 可能给字符串或对象，这里做个兜底
  if (searchFormData.customer) {
    if (typeof searchFormData.customer === 'string') {
      params.customer = searchFormData.customerId || searchFormData.customer
    } else {
      const obj = searchFormData.customer as any
      params.customer = obj.name || obj.customerName || ''
    }
  }

  if (searchFormData.data) params.data = searchFormData.data as string
  if (searchFormData.startTime) params.startTime = searchFormData.startTime as string
  if (searchFormData.endTime) params.endTime = searchFormData.endTime as string
  if (searchFormData.goods) params.name = searchFormData.goods as string
  if (searchFormData.number) params.number = searchFormData.number as string
  if (searchFormData.warehouse) params.warehouse = searchFormData.warehouseId || searchFormData.warehouse as string

  const t = mapOrderTypeToType(searchFormData.orderType as string)
  if (t !== undefined) params.type = t

  return params
}

// 后端 row -> 前端表格行
const mapBackendRowToItem = (item: any): SalesDetailRow => {
  return {
    id: item.id ?? undefined,
    unitType: '销售单据', // 后端没给，就写个固定文案
    orgName: item.frame ?? '',
    customerName: item.customer ?? '',
    orderDate: item.time ?? '',
    orderNo: item.number ?? '',
    orderType: mapTypeToOrderType(item.type),
    productName: item.name ?? '',
    auxiliaryAttr: item.attr ?? '',
    warehouse: item.warehouse ?? '',
    unit: item.unit ?? '',
    unitPrice: Number(item.price ?? 0),
    quantity: Number(item.nums ?? 0),
    discountAmount: Number(item.dsc ?? 0),
    amount: Number(item.total ?? 0),
    taxAmount: Number(item.tat ?? 0),
    totalAmount: Number(item.tpt ?? 0),
    remark: item.data ?? ''
  }
}

// ====================== 5. 调用查询接口 ======================

let latestQuery = 0
const fetchTableData = async () => {
  const query = ++latestQuery
  loading.value = true
  try {
    const params: SalesDetailFormQueryUsingGetParams = {
      pageIndex: currentPage.value,
      pageSize: pageSize.value,
      ...(buildQueryParams() as any)
    }

    const res = await salesDetailFormQueryUsingGet({ params })
    if (query !== latestQuery) return

    const anyRes: any = res
    let pageWrapper: PageDTO14 | undefined

    // 兼容多种分页结构
    if (anyRes?.data?.data?.rows || anyRes?.data?.data?.total != null) {
      pageWrapper = anyRes.data.data as PageDTO14
    } else if (anyRes?.data?.rows || anyRes?.data?.total != null) {
      pageWrapper = anyRes.data as PageDTO14
    } else if (anyRes?.rows || anyRes?.total != null) {
      pageWrapper = anyRes as PageDTO14
    } else {
      throw new Error('销售明细返回格式异常，请刷新重试')
    }

    const rows = pageWrapper?.rows ?? []
    const totalCount = pageWrapper?.total ?? 0

    tableData.value = rows.map((item: any) => mapBackendRowToItem(item))
    total.value = totalCount
  } catch (error: any) {
    if (query !== latestQuery) return
    ElMessage.error(error?.message || '获取销售明细表失败')
    tableData.value = []
    total.value = 0
  } finally {
    if (query === latestQuery) loading.value = false
  }
}

// ====================== 6. 搜索 / 刷新 ======================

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

    const commonParams = buildQueryParams()
    const params: SalesDetailFormOpenApiExportUsingGetParams = {
      pageIndex: 1,
      pageSize: 99999,
      ...(commonParams as any)
    }

    const res = await salesDetailFormOpenApiExportUsingGet({ params })
    const exportRes: any = res
    const blob: Blob = exportRes?.data ?? exportRes

    if (!(blob instanceof Blob) || !blob.size || /json|text/.test(blob.type)) {
      throw new Error('未能导出明细，请检查筛选条件后重试')
    }
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `销售明细表_${new Date().toISOString().split('T')[0]}.xlsx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)

    ElMessage.success('已导出符合条件的全部明细')
  } catch (error: any) {
    console.error('导出销售明细表失败', error)
    ElMessage.error(error?.message || '导出销售明细表失败')
  }
}



const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  fetchTableData()
}

const handleCurrentChange = (page: number) => {
  currentPage.value = page
  fetchTableData()
}

// ====================== 10. 初始化
onMounted(() => {
  // 默认就按空条件拉一页数据
  fetchTableData()
})
</script>

<style scoped>
.sys.area {
  position: relative;
  padding: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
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


.operation-bar { margin-bottom: 12px; }

</style>
