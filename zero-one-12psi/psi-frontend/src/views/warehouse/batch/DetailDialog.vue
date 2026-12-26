<template>
  <div class="stockDetail">
    <el-dialog
      v-model="dialog"
      title="批次详情"
      width="min(900px, 94vw)"
      @closed="handleClosed"
      :append-to-body="true"
    >
      <strong>{{ batchData.name }}</strong>
      <LedgerFilters v-model="filters" @search="handleSearch" @reset="reset" />
      <NormalTable
        v-loading="loading"
        height="clamp(220px, 42vh, 380px)"
        :tabdata="tableData"
        :tabdatacolumns="columns"
        :empty-text="loading ? '正在查询批次流水' : loadError ? '批次流水加载失败，请重新查询' : '暂无批次流水'"
        @update:tabdata="changePage"
      />
      <template #footer>
        <el-button v-if="loadError" type="primary" @click="refresh">重新加载</el-button>
        <el-button :disabled="loading || !tableData.total" @click="handleExport">导出筛选结果</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue'
import NormalTable from '@/components/normaltable/NormalTable.vue'
import type { MyTableColumn } from '@/components/normaltable/type'
import LedgerFilters from '../inventory/LedgerFilters.vue'
import { useLedgerFilters } from '../inventory/useLedgerFilters'
import { useStockPage } from '../inventory/useStockPage'
import { getBatchDetailList, exportBatchDetailExcel } from '@/apis/warehouse/batch/index'
import type { BatchDetailRequest } from '@/apis/warehouse/batch/type'
import type { BatchDetailDTO } from '@/apis/warehouse/batch/type'
import { ElMessage } from 'element-plus'
import { formatDateTime } from '@/utils/time'

const props = defineProps<{
  visible: boolean
  batchData: { batchIds: string[]; warehouseIds?: string[]; name?: string }
}>()

// 定义emits
const emit = defineEmits<{
  (event: 'update:visible', value: boolean): void
  (event: 'closed'): void
}>()

// 弹窗显示状态
const dialog = computed({
  get: () => props.visible,
  set: (value: boolean) => emit('update:visible', value)
})

// 流水列表
const columns: MyTableColumn[] = [
  {
    prop: 'frame',
    label: '所属组织',
    align: 'center',
    width: '120px',
    formatter: (row: BatchDetailDTO) => {
      return row.frame || '-'
    }
  },
  {
    prop: 'time',
    label: '操作时间',
    align: 'center',
    width: '120px',
    formatter: (row: BatchDetailDTO) => {
      if (!row.time) return '-'
      const time = typeof row.time === 'string' ? new Date(row.time) : row.time
      return formatDateTime(time) || '-'
    }
  },
  {
    prop: 'type',
    label: '单据类型',
    align: 'center',
    width: '120px',
    formatter: (row: BatchDetailDTO) => {
      const typeMap: Record<string, string> = {
        buy: '采购单',
        bre: '采购退货单',
        sell: '销售单',
        sre: '销售退货单',
        swapOut: '调拨单-出',
        swapEnter: '调拨单-入',
        entry: '其它入库单',
        extry: '其它出库单'
      }
      return typeMap[row.type || ''] || row.type || '-'
    }
  },
  {
    prop: 'number',
    label: '单据编号',
    align: 'center',
    minWidth: '200px',
    formatter: (row: BatchDetailDTO) => {
      return row.number || '-'
    }
  },
  {
    prop: 'info',
    label: '操作类型',
    align: 'center',
    width: '100px',
    formatter: (row: BatchDetailDTO) => {
      return row.info || '-'
    }
  },
  {
    prop: 'nums',
    label: '操作数量',
    align: 'center',
    width: '100px',
    formatter: (row: BatchDetailDTO) => {
      const num = Number(row.nums || 0)
      if (!num) return '0'
      return row.info === '减少' || num < 0 ? '-' + Math.abs(num) : '+' + num
    }
  }
]

type Filters = Pick<BatchDetailRequest, 'pid' | 'warehouseIds' | 'number' | 'type' | 'startTime' | 'endTime'>

const { filters, resetFilters, readFilters } = useLedgerFilters()
const {
  page: tableData, applied, loading, loadError, refresh, clear, search, changePage
} = useStockPage<Filters, BatchDetailDTO>(20, getBatchDetailList)

watch([dialog, () => props.batchData], ([open]) => {
  if (!open || !props.batchData?.batchIds?.length) {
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
  if (!dialog.value || !props.batchData?.batchIds?.length) return
  const query = readFilters()
  if (!query) return
  void search({
    pid: props.batchData.batchIds,
    warehouseIds: props.batchData.warehouseIds || [],
    number: query.documentNumber,
    type: query.documentTypes,
    startTime: query.startDate,
    endTime: query.endDate
  })
}

function handleExport() {
  if (!applied.value || loading.value || !tableData.total) return
  const params = { ...applied.value, pageIndex: 1, pageSize: 10000 }

  ElMessage.info('正在导出批次详情...')
  exportBatchDetailExcel(
    params,
    (blob) => {
      const filename = `批次详情_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.xlsx`
      const url = window.URL.createObjectURL(
        new Blob([blob], {
          type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })
      )
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(url)
      ElMessage.success('导出成功')
    },
    (error) => {
      ElMessage.error(
        (error instanceof Error && error.message) || (error as any)?.message || '导出失败'
      )
    }
  )
}

// 处理弹窗关闭
function handleClosed() {
  if (dialog.value) return
  emit('closed')
}
</script>

<style scoped>
strong { display: block; margin-bottom: 12px; }
</style>
