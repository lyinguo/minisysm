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

    <PostedDetailTable kind="采购" :rows="tableData" :total="total" :loading="loading"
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
        orgName: item.frame,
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
  padding: 0;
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


.operation-bar { margin-bottom: 12px; }

</style>
