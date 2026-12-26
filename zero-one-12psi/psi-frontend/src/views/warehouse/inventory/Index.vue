<template>
  <div ref="area" class="stock area">
    <div class="layout">
      <SearchPopover @search="handleSearch" />
      <el-button-group>
        <el-button :disabled="loading || !tablePageData.total" @click="handleExport">导出</el-button>
        <el-button :loading="loading" @click="fetchInventoryData">刷新</el-button>
      </el-button-group>
    </div>
    <p v-if="loadError" class="notice error" role="alert">库存加载失败，请点击刷新重试。</p>
    <p v-else class="notice">
      <strong>账面库存</strong> 包含待出库数量。销售可发量只算本组织和公共仓的剩余现货。
      任一所选仓库的分项库存达到或低于阈值时会预警。虚拟仓只供标记，不能发货。
    </p>

    <NormalTable
      v-loading="loading"
      :tabdata="tablePageData"
      :istabexpand="false"
      :istabmultiple="false"
      :tabattr="tableAttr"
      @update:tabdata="handlePageChange"
    >
      <template #columns>
        <el-table-column v-if="compact" label="商品与仓库分布" :width="Math.max(190, availableWidth - 90)">
          <template #default="{ row }">
            <div class="compact-stock">
              <strong>{{ row.name }} · {{ row.totalStock }} {{ row.unit }}</strong>
              <StockLocations :warehouses="row.goodsWarehouses" :total="row.totalStock" :unit="row.unit"
                              :service="row.service" :low-stock="row.lowStock" />
            </div>
          </template>
        </el-table-column>
        <el-table-column v-else prop="name" label="商品名称" width="180" fixed="left" />
        <el-table-column v-if="!compact" prop="totalStock" label="账面库存" width="110" />
        <el-table-column v-if="!compact" label="仓库分布" min-width="310" align="left">
          <template #default="{ row }">
            <StockLocations :warehouses="row.goodsWarehouses" :total="row.totalStock" :unit="row.unit"
                            :service="row.service" :low-stock="row.lowStock" />
          </template>
        </el-table-column>
        <el-table-column prop="threshold" label="库存预警阈值" min-width="120px">
          <template #default="{ row }">{{ row.service ? '不适用' : (row.threshold ?? '未设置') }}</template>
        </el-table-column>
        <el-table-column prop="number" label="商品编号" min-width="160px" />
        <el-table-column prop="spec" label="规格型号" min-width="160px" />
        <el-table-column prop="categoryName" label="商品分类" min-width="120px" />
        <el-table-column prop="brand" label="商品品牌" min-width="120px" />
        <el-table-column prop="unit" label="商品单位" min-width="120px" />
        <el-table-column prop="code" label="商品条码" min-width="160px" />
        <el-table-column prop="remark" label="商品备注" min-width="160px" />

        <!-- 操作列 - 使用自定义模板 -->
        <el-table-column :label="compact ? '操作' : '相关操作'" :width="compact ? 88 : 100" fixed="right">
          <template #default="scope">
            <el-button @click="showStockDetail(scope.row)" size="small">详情</el-button>
          </template>
        </el-table-column>
      </template>
    </NormalTable>

    <DetailDialog
      v-model:visible="stockDetailDialog.visible"
      :goods-data="stockDetailDialog.goodsData"
      @closed="stockDetailDialog.goodsData = null"
      @export="handleDetailExport"
    />
  </div>
</template>

<script lang="ts" setup>
import { usePageRevisit } from '@/composables/usePageRevisit'
import { computed, ref, reactive, onMounted, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import NormalTable from '@/components/normaltable/NormalTable.vue'
import type { PageDTO } from '@/components/normaltable/type'
import SearchPopover from './SearchPopover.vue'
import DetailDialog from './DetailDialog.vue'
import StockLocations from './StockLocations.vue'
import { getInventoryList, exportInventoryExcel, exportInventoryDetailExcel } from '@/apis/warehouse/inventory/index'
import type { InventoryList, InventoryListRequest } from '@/apis/warehouse/inventory/type'

const area = ref<HTMLElement>()
const availableWidth = ref(0)
const compact = computed(() => availableWidth.value > 0 && availableWidth.value < 710)
let observer: ResizeObserver | undefined
onMounted(() => {
  if (!area.value || typeof ResizeObserver === 'undefined') return
  observer = new ResizeObserver(([entry]) => {
    if (entry.contentRect.width) availableWidth.value = Math.floor(entry.contentRect.width)
  })
  observer.observe(area.value)
})
onBeforeUnmount(() => observer?.disconnect())

const stockDetailDialog = reactive({
  visible: false,
  goodsData: null as InventoryList | null
})
const tablePageData = reactive<PageDTO<InventoryList>>({
  rows: [], total: 0, pageIndex: 1, pageSize: 30
})
const filters = ref<InventoryListRequest>({})
const tableAttr = {
  'tree-props': { children: 'attrs' },
  'row-key': 'id'
}

function processInventoryData(data: InventoryList[]) {
  return data.map(item => ({
    ...item,
    attrs: item.attrs?.map((attr, index) => ({
      ...attr,
      id: item.id + '-' + (attr.attrId || index),
      pid: item.id,
      name: attr.attrName,
      unit: item.unit,
      goodsWarehouses: attr.warehouses || []
    }))
  }))
}

function showStockDetail(row: InventoryList) {
  stockDetailDialog.goodsData = {
    ...row,
    id: row.pid || row.id,
    warehouseIds: filters.value.warehouseId
  }
  stockDetailDialog.visible = true
}

const loading = ref(false)
const loadError = ref(false)
let requestVersion = 0
async function fetchInventoryData() {
  const version = ++requestVersion
  loading.value = true
  loadError.value = false
  try {
    const params = {
      ...filters.value,
      pageIndex: tablePageData.pageIndex,
      pageSize: tablePageData.pageSize
    }
    await getInventoryList(params, data => {
      if (version !== requestVersion) return
      tablePageData.rows = processInventoryData(data.rows || [])
      tablePageData.total = data.total || 0
    }, error => { throw error })
  } catch {
    if (version !== requestVersion) return
    tablePageData.rows = []
    tablePageData.total = 0
    loadError.value = true
  } finally {
    if (version === requestVersion) loading.value = false
  }
}

function handleSearch(params: InventoryListRequest) {
  filters.value = params
  tablePageData.pageIndex = 1
  void fetchInventoryData()
}

function handlePageChange(data: PageDTO<InventoryList>) {
  tablePageData.pageIndex = data.pageIndex
  tablePageData.pageSize = data.pageSize
  void fetchInventoryData()
}

function handleDetailExport() {
  const goods = stockDetailDialog.goodsData
  if (!goods?.id) return
  void exportInventoryDetailExcel(
    goods.id, goods.warehouseIds || [],
    blob => handleExportSuccess(blob, '库存详情'),
    error => ElMessage.error(error?.message || '库存详情导出失败，请重试')
  )
}

function handleExport() {
  void exportInventoryExcel(
    { ...filters.value },
    blob => handleExportSuccess(blob),
    error => ElMessage.error(error?.message || '库存导出失败，请重试')
  )
}

function handleExportSuccess(blobData: any, title = '库存列表') {

  try {
    const filename = `${title}_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.xlsx`

    // 创建下载链接
    const blob = new Blob([blobData], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)

    ElMessage({
      type: 'success',
      message: '导出成功'
    })
  } catch (error) {
    console.error('文件下载错误:', error)
    ElMessage({
      type: 'error',
      message: '文件下载失败'
    })
  }
}

usePageRevisit(fetchInventoryData)
onMounted(fetchInventoryData)
</script>

<style scoped>
.layout { display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; align-items: center; }
.compact-stock { display: inline-flex; flex-direction: column; align-items: flex-start; gap: 6px; max-width: 100%; text-align: left; }
.notice { color: var(--el-text-color-regular); font-size: 13px; line-height: 1.7; margin: 12px 0; }
.notice strong { color: #855009; }
.error { color: var(--el-color-danger); }
</style>
