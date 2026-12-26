<template>
  <StockSearchForm warehouse-param="warehouseId" :extra-fields="fields" @search="emit('search', $event)" />
</template>

<script setup lang="ts">
import type { CustomField } from '@/components/goodSearchConpoent/type'
import type { InventoryListRequest } from '@/apis/warehouse/inventory/type'
import StockSearchForm from './StockSearchForm.vue'

const emit = defineEmits<{ search: [params: InventoryListRequest] }>()
const fields: CustomField[] = [
  { key: 'goodsRemark', label: '请输入商品备注', type: 'input' },
  {
    key: 'stockState',
    label: '请选择库存类型',
    type: 'select',
    options: [
      { label: '常规库存', value: 0 },
      { label: '非零库存', value: 1 },
      { label: '预警库存', value: 2 }
    ]
  }
]
</script>
