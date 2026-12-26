<template>
  <form class="history-filters" @submit.prevent="emit('search')">
    <el-input v-model="filters.documentNumber" clearable aria-label="单据编号" placeholder="输入单据编号" />
    <el-select v-model="filters.documentTypes" aria-label="单据类型" placeholder="全部单据类型"
           multiple collapse-tags collapse-tags-tooltip clearable>
      <el-option v-for="type in documentTypes" :key="type.value" v-bind="type" />
    </el-select>
    <el-date-picker v-model="filters.startDate" value-format="YYYY-MM-DD" type="date" placeholder="开始日期" />
    <el-date-picker v-model="filters.endDate" value-format="YYYY-MM-DD" type="date" placeholder="结束日期" />
    <div class="history-actions">
      <el-button type="primary" native-type="submit">查询</el-button>
      <el-button @click="emit('reset')">重置</el-button>
    </div>
  </form>
</template>

<script lang="ts" setup>
import type { LedgerFilters } from './useLedgerFilters'

const filters = defineModel<LedgerFilters>({ required: true })
const emit = defineEmits<{ search: []; reset: [] }>()

const documentTypes = [
  { label: '采购单', value: 'buy' },
  { label: '采购退货单', value: 'bre' },
  { label: '销售单', value: 'sell' },
  { label: '销售退货单', value: 'sre' },
  { label: '调拨单', value: 'swap' },
  { label: '其他入库（含盘盈）', value: 'entry' },
  { label: '其他出库（含盘亏）', value: 'extry' }
]
</script>

<style scoped>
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
</style>
