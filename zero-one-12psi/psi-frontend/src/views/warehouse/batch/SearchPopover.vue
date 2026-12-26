<template>
  <StockSearchForm warehouse-param="warehouseIds" :extra-fields="fields" @search="emit('search', $event)" />
</template>

<script setup lang="ts">
import type { CustomField } from '@/components/goodSearchConpoent/type'
import type { BatchListRequest } from '@/apis/warehouse/batch/type'
import StockSearchForm from '../inventory/StockSearchForm.vue'

const emit = defineEmits<{ search: [params: BatchListRequest] }>()
const fields: CustomField[] = [
  { key: 'batchNumber', label: '请输入批次号码', type: 'input' },
  { key: 'productDate', label: '请选择生产日期', type: 'date', valueFormat: 'YYYY-MM-DD' },
  {
    key: 'batchState',
    label: '查询类型',
    type: 'select',
    options: [
      { label: '常规批次', value: 0 },
      { label: '预警批次', value: 1 }
    ]
  }
]
</script>
