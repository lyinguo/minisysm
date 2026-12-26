<template>
  <div class="stockDetail">
    <el-dialog
      v-model="dialog"
      title="库存详情"
      width="min(900px, 94vw)"
      @closed="handleClosed"
      :append-to-body="true"
    >
      <div class="detail-summary" v-if="goodsData">
        <strong>{{ goodsData.name }}</strong>
        <StockLocations :service="goodsData.service" :warehouses="goodsData.goodsWarehouses" :total="goodsData.totalStock" :unit="goodsData.unit" />
      </div>
      <form class="history-filters" @submit.prevent="handleSearch">
        <el-input v-model="filters.documentNumber" clearable aria-label="单据编号" placeholder="输入单据编号" />
        <el-select v-model="filters.documentTypes" aria-label="单据类型" placeholder="全部单据类型"
                   multiple collapse-tags collapse-tags-tooltip clearable>
          <el-option v-for="type in documentTypes" :key="type.value" v-bind="type" />
        </el-select>
        <el-date-picker v-model="filters.startDate" value-format="YYYY-MM-DD" type="date" placeholder="开始日期" />
        <el-date-picker v-model="filters.endDate" value-format="YYYY-MM-DD" type="date" placeholder="结束日期" />
        <div class="history-actions">
          <el-button type="primary" native-type="submit">查询</el-button>
          <el-button @click="reset">重置</el-button>
        </div>
      </form>
      <NormalTable
        v-loading="loading"
        height="clamp(220px, 42vh, 380px)"
        :tabdata="tableData"
        :tabdatacolumns="columns"
        :emptyText="loading ? '正在查询出入库流水' : loadError ? '库存流水加载失败，请重新查询' : '暂无出入库流水'"
        @update:tabdata="handleTableDataUpdate"
      />
      <!-- 底部操作区域插槽 -->
      <template #footer>
        <div class="footer-button">
          <el-button v-if="loadError" type="primary" @click="refresh">重新加载</el-button>
          <el-button @click="handleExport">
            {{ goodsData?.warehouseIds?.length ? '导出此仓该商品全部流水' : '导出该商品全部流水' }}
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { reactive, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { useStockPage } from './useStockPage'
import StockLocations from './StockLocations.vue'
import NormalTable from '@/components/normaltable/NormalTable.vue'
import type { MyTableColumn } from '@/components/normaltable/type'
import { getInventoryDetailList } from '@/apis/warehouse/inventory/index'
import type { InventoryDetailDTO, InventoryDetailRequest, InventoryList } from '@/apis/warehouse/inventory/type'
import { formatDateTime } from '@/utils/time'

// 定义props
interface Props {
  visible: boolean
  goodsData: InventoryList
}

const props = withDefaults(defineProps<Props>(), {
  visible: false
})

// 定义emits
const emit = defineEmits<{
  (event: 'update:visible', value: boolean): void
  (event: 'closed'): void
  (event: 'export'): void
}>()

// 弹窗显示状态
const dialog = computed({
  get: () => props.visible,
  set: (value: boolean) => emit('update:visible', value)
})

const documentTypes = [
  { label: '采购单', value: 'buy' },
  { label: '采购退货单', value: 'bre' },
  { label: '销售单', value: 'sell' },
  { label: '销售退货单', value: 'sre' },
  { label: '调拨单', value: 'swap' },
  { label: '其他入库（含盘盈）', value: 'entry' },
  { label: '其他出库（含盘亏）', value: 'extry' }
]
function emptyFilters() {
  return { documentNumber: '', documentTypes: [] as string[], startDate: '', endDate: '' }
}
const filters = reactive(emptyFilters())

// 表格列定义 - 根据新的接口结构调整
const columns: MyTableColumn[] = [
  {
    prop: 'frameName',
    label: '所属组织',
    align: 'center',
    minWidth: '120'
  },
  {
    prop: 'time',
    label: '操作时间',
    align: 'center',
    minWidth: '150',
    formatter: (row: InventoryDetailDTO) => {
      if (!row.time) return '-'
      const time = typeof row.time === 'string' ? new Date(row.time) : row.time
      return formatDateTime(time) || '-'
    }
  },
  {
    prop: 'type',
    label: '单据类型',
    align: 'center',
    minWidth: '120'
  },
  {
    prop: 'number',
    label: '单据编号',
    align: 'center',
    minWidth: '200'
  },
  {
    prop: 'direction',
    label: '操作类型',
    align: 'center',
    minWidth: '100',
    formatter: (row: InventoryDetailDTO) => {
      return row.direction === 1 ? '入库' : '出库'
    }
  },
  {
    prop: 'nums',
    label: '操作数量',
    align: 'center',
    minWidth: '100',
    formatter: (row: InventoryDetailDTO) => {
      const num = row.nums || 0
      const direction = row.direction
      const prefix = direction === 1 ? '+' : '-'
      return `${prefix}${num}`
    }
  }
]

const {
  page: tableData, loading, loadError, applied, refresh, clear, search,
  changePage: handleTableDataUpdate
} = useStockPage<InventoryDetailRequest, InventoryDetailDTO>(20, getInventoryDetailList)

watch([dialog, () => props.goodsData], ([open]) => {
  if (!open) {
    clear()
    return
  }
  reset()
}, { immediate: true })

function reset() {
  Object.assign(filters, emptyFilters())
  handleSearch()
}

function handleSearch() {
  if (!dialog.value || !props.goodsData.id) return
  if (filters.startDate && filters.endDate && filters.startDate > filters.endDate) {
    ElMessage.warning('开始日期不能晚于结束日期')
    return
  }
  // InventoryDetailMapper compares ledger codes, and records a transfer on both sides.
  const codes = filters.documentTypes.flatMap(type => type === 'swap' ? ['swap', 'swapOut', 'swapEnter'] : [type])
  void search({
    goodsId: props.goodsData.id,
    attrName: props.goodsData.attrName,
    warehouseIds: props.goodsData.warehouseIds,
    documentNumber: filters.documentNumber?.trim() || undefined,
    documentTypes: codes.length ? codes : undefined,
    startDate: filters.startDate || undefined,
    endDate: filters.endDate || undefined
  })
}

function handleExport() {
  emit('export')
}

// 处理弹窗关闭
function handleClosed() {
  if (!dialog.value) emit('closed')
}

// 暴露方法给父组件
defineExpose({
  refresh,
  getTableData: () => tableData,
  getSearchParams: () => applied.value,
  getFormData: () => filters
})
</script>

<style lang="scss" scoped>
.history-filters {
  display: grid;
  grid-template-columns: minmax(130px, 1.15fr) minmax(140px, 1fr) 140px 140px auto;
  gap: 8px;
  margin-bottom: 14px;
}
.history-filters :deep(.el-date-editor) { width: 100%; }
.history-actions { display: flex; }
@media (max-width: 850px) {
  .history-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .history-actions { grid-column: 1 / -1; }
}

.detail-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 14px;
}
.footer-button {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: space-between;
  align-items: center;
}
</style>
