<!--
 * @Description: 仓库管理-批次查询主页面
-->
<template>
  <div class="stock area">
    <div class="layout">
      <SearchPopover @search="handleSearch" />
      <el-button-group>
        <el-button :disabled="loading || !tablePageData.total" @click="handleExport">导出</el-button>
        <el-button :loading="loading" @click="handleReload">刷新</el-button>
      </el-button-group>
    </div>
    <p v-if="loadError" role="alert">{{ loadError }}</p>

    <NormalTable
      v-loading="loading"
      :tabdata="tablePageData"
      :empty-text="loading ? '正在查询批次' : loadError ? '批次查询失败' : '没有符合条件的批次'"
      :istabexpand="false"
      :istabmultiple="false"
      :tabattr="tableAttr"
      @update:tabdata="handlePageChange"
    >
      <template #columns>
        <el-table-column prop="name" label="商品名称" width="220px" fixed="left" />
        <el-table-column prop="totalStock" label="库存数量" width="120px" />
        <el-table-column label="仓库">
          <template v-for="column in tableColumn" :key="column.key">
            <el-table-column :prop="column.key" :label="column.name" width="90px" />
          </template>
        </el-table-column>
        <el-table-column prop="protect" label="保质期(天)" width="120px" />
        <el-table-column prop="startTime" label="生产日期" width="160px" />
        <el-table-column prop="endTime" label="过期日期" width="160px" />
        <el-table-column prop="number" label="商品编号" width="160px" />
        <el-table-column prop="spec" label="规格型号" width="160px" />
        <el-table-column prop="categoryName" label="商品分类" width="120px" />
        <el-table-column prop="brand" label="商品品牌" width="120px" />
        <el-table-column prop="unit" label="商品单位" width="120px" />
        <el-table-column prop="code" label="商品条码" width="160px" />
        <el-table-column prop="data" label="商品备注" width="160px" />

        <el-table-column label="相关操作" min-width="120px" fixed="right">
          <template #default="scope">
            <el-button size="small" @click="showBatchDetail(scope.row)">详情</el-button>
          </template>
        </el-table-column>
      </template>
    </NormalTable>

    <DetailDialog
      v-if="batchDetailDialog.batchData"
      v-model:visible="batchDetailDialog.visible"
      :batch-data="batchDetailDialog.batchData"
      @closed="handleDetailDialogClose"
    />
  </div>
</template>

<script lang="ts" setup>
import { useStockPage } from '../inventory/useStockPage'
import { computed, reactive, onMounted, onDeactivated } from 'vue'
import { ElMessage } from 'element-plus'
import NormalTable from '@/components/normaltable/NormalTable.vue'
import SearchPopover from './SearchPopover.vue'
import DetailDialog from './DetailDialog.vue'
import { getBatchList, exportBatchExcel } from '@/apis/warehouse/batch/index'
import type {
  BatchDTO,
  BatchNumberDTO,
  BatchAttrDTO,
  BatchListRequest,
  WarehouseStockDTO
} from '@/apis/warehouse/batch/type'

interface TableColumn {
  key: string
  name: string
}

const batchDetailDialog = reactive({
  visible: false,
  batchData: null as any
})

const {
  page: tablePageData, loading, loadError, applied, search: handleSearch,
  refresh: handleReload, changePage: handlePageChange
} = useStockPage<BatchListRequest, BatchDTO>(30, '批次加载失败，请点击刷新重试。', async (params) => {
  const data = await getBatchList(params)
  return { total: data.total, rows: processBatchData(data.rows || []) }
})

const tableAttr = reactive({
  'row-key': 'key',
  'tree-props': { children: 'children' },
  'header-cell-style': { textAlign: 'center', backgroundColor: '#f5f7fa' },
  'cell-style': { textAlign: 'center' }
})

function applyWarehouseColumns(row: Record<string, any>, warehouses?: WarehouseStockDTO[]) {
  warehouses?.forEach((wh) => {
    if (wh.warehouseId) {
      row[wh.warehouseId] = wh.stockNum
    }
  })
}

function buildBatchRow(item: BatchDTO, batch: BatchNumberDTO, attrName = '') {
  const firstDoc = batch.batchDocuments?.[0]
  const batchRow: Record<string, any> = {
    key: `batch_${firstDoc?.batchId || item.id}_${batch.batchNumber}`,
    level: 'batch',
    id: firstDoc?.batchId,
    batchId: firstDoc?.batchId,
    goodsId: item.id,
    batchNumber: batch.batchNumber,
    name: attrName ? `${attrName} / ${batch.batchNumber}` : batch.batchNumber,
    totalStock: batch.totalStock ?? batch.batchDocuments?.reduce((sum, doc) => sum + Number(doc.nums ?? 0), 0),
    number: item.number,
    spec: item.spec,
    brand: item.brand,
    categoryName: item.categoryName,
    unit: item.unit,
    code: item.code,
    data: item.data,
    protect: item.protect,
    startTime: firstDoc?.productDate || '-',
    endTime: firstDoc?.expireDate || '-',
    batchDocuments: batch.batchDocuments || [],
    batchIds: collectBatchIdsFromNumber(batch)
  }
  return batchRow
}

function collectBatchIdsFromNumber(batch: BatchNumberDTO): string[] {
  const ids = new Set<string>()
  batch.batchDocuments?.forEach((doc) => {
    if (doc.batchId) ids.add(doc.batchId)
  })
  return Array.from(ids)
}

function collectBatchIdsFromGoods(item: BatchDTO): string[] {
  const ids = new Set<string>()
  item.noAttrBatches?.forEach((batch) => {
    collectBatchIdsFromNumber(batch).forEach((id) => ids.add(id))
  })
  item.attrBatches?.forEach((attr) => {
    attr.batches?.forEach((batch) => {
      collectBatchIdsFromNumber(batch).forEach((id) => ids.add(id))
    })
  })
  return Array.from(ids)
}

const processBatchData = (data: BatchDTO[]) => {
  return data.map((item) => {
    const processedItem: Record<string, any> = {
      ...item,
      key: `goods_${item.id}`,
      level: 'goods',
      batchIds: collectBatchIdsFromGoods(item),
      children: [] as Record<string, any>[]
    }

    applyWarehouseColumns(processedItem, item.goodsWarehouses)

    if (item.attrBatches && item.attrBatches.length > 0) {
      processedItem.children = item.attrBatches.map((attr: BatchAttrDTO) => {
        const attrRow: Record<string, any> = {
          key: `attr_${item.id}_${attr.attrName}`,
          level: 'attr',
          goodsId: item.id,
          batchIds: [...new Set(attr.batches?.flatMap(collectBatchIdsFromNumber))],
          name: attr.attrName,
          totalStock: attr.attrStock,
          number: item.number,
          spec: item.spec,
          brand: item.brand,
          categoryName: item.categoryName,
          unit: item.unit,
          code: item.code,
          data: item.data,
          protect: item.protect,
          children: (attr.batches || []).map((batch) => buildBatchRow(item, batch, attr.attrName || ''))
        }
        return attrRow
      })
    } else {
      processedItem.children = (item.noAttrBatches || []).map((batch) => buildBatchRow(item, batch))
    }

    if (processedItem.children.length === 0) {
      processedItem.startTime = '-'
      processedItem.endTime = '-'
    } else if (!item.attrBatches?.length) {
      const first = processedItem.children[0]
      processedItem.startTime = first.startTime
      processedItem.endTime = first.endTime
    }

    return processedItem
  })
}

function showBatchDetail(row: any) {
  const batchIds: string[] =
    row.batchIds?.length > 0
      ? row.batchIds
      : row.batchId
        ? [row.batchId]
        : []

  if (batchIds.length === 0) {
    ElMessage.warning('该商品暂无批次流水，请先做其它入库/采购入库生成批次')
    return
  }

  batchDetailDialog.batchData = {
    batchIds,
    warehouseIds: applied.value?.warehouseIds || [],
    goodsId: row.goodsId || row.id,
    name: row.name,
    number: row.number,
    batchNumber: row.batchNumber,
    spec: row.spec,
    categoryName: row.categoryName,
    brand: row.brand,
    unit: row.unit,
    code: row.code,
    data: row.data,
    totalStock: row.totalStock,
    protect: row.protect,
    startTime: row.startTime,
    endTime: row.endTime
  }
  batchDetailDialog.visible = true
}

function handleDetailDialogClose() {
  batchDetailDialog.visible = false
  batchDetailDialog.batchData = null
}

const tableColumn = computed(() => {
  const warehouseMap = new Map<string, TableColumn>()
  tablePageData.rows?.forEach((item) => {
    item.goodsWarehouses?.forEach((wh) => {
      if (wh.warehouseId && wh.warehouseName) {
        warehouseMap.set(wh.warehouseId, {
          key: wh.warehouseId,
          name: wh.warehouseName
        })
      }
    })
  })
  return Array.from(warehouseMap.values())
})

function downloadBlob(blobData: Blob, title: string) {
  const filename = `${title}_${new Date().toISOString().slice(0, 19).replace(/:/g, '-')}.xlsx`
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
  ElMessage.success('导出成功')
}

function handleExport(): void {
  ElMessage.info('正在导出数据...')
  exportBatchExcel(
    { ...applied.value },
    (blob) => downloadBlob(blob, '批次列表'),
    (error) => {
      ElMessage.error(
        (error instanceof Error && error.message) || (error as any)?.message || '导出失败'
      )
    }
  )
}

onMounted(() => handleSearch({}))
onDeactivated(handleDetailDialogClose)
</script>

<style scoped>
[role="alert"] { color: var(--el-color-danger); }
.layout {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
  justify-content: space-between;
  align-items: center;
}
:deep(.el-table .el-table__header-wrapper .el-table__header .el-table__cell:first-child),
:deep(.el-table .el-table__body-wrapper .el-table__body .el-table__cell:first-child) {
  text-align: left !important;
}
</style>
