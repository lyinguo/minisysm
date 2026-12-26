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
      <LedgerFilters v-model="filters" @search="handleSearch" @reset="reset" />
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
import { computed, watch } from 'vue'
import LedgerFilters from './LedgerFilters.vue'
import { useLedgerFilters } from './useLedgerFilters'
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

const { filters, resetFilters, readFilters } = useLedgerFilters()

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
  resetFilters()
  handleSearch()
}

function handleSearch() {
  if (!dialog.value || !props.goodsData.id) return
  const query = readFilters()
  if (!query) return
  void search({
    goodsId: props.goodsData.id,
    attrName: props.goodsData.attrName,
    warehouseIds: props.goodsData.warehouseIds,
    ...query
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
  getFormData: () => filters.value
})
</script>

<style lang="scss" scoped>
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
