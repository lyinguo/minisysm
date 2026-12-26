<script setup lang="ts">
import { computed } from 'vue'
import type { WarehouseStockDTO } from '@/apis/warehouse/inventory/type'

const props = defineProps<{
  warehouses?: WarehouseStockDTO[]
  total?: number
  unit?: string
  service?: boolean
  lowStock?: boolean
}>()

// Virtual locations are display values only. Never send one back as a warehouse ID.
const locations = computed(() => {
  const groups = new Map<string, { label: string; virtual: boolean; amount: number }>()
  for (const row of props.warehouses || []) {
    const id = row.warehouseId?.trim()
    const name = row.warehouseName?.trim()
    const label = name || '虚拟仓 · ' + (id || '待核实')
    const key = id || label
    const item = groups.get(key) || { label, virtual: !id || !name || name.startsWith('虚拟仓 · '), amount: 0 }
    item.amount += Number(row.stockNum ?? 0)
    groups.set(key, item)
  }
  if (!groups.size) {
    const amount = Number(props.total ?? 0)
    if (props.service && amount === 0) return []
    return [{ label: amount === 0 ? '虚拟待入库仓' : '虚拟仓 · 待核实', virtual: true, amount }]
  }
  return [...groups.values()]
})
</script>
<template>
  <div class="stock-locations">
    <span v-if="service && !locations.length">服务项目（无实物库存）</span>
    <span v-else-if="!service && lowStock" class="low-stock">库存预警</span>
    <span v-for="(loc, index) in locations" :key="index" class="location" :class="{ virtual: loc.virtual }">
      {{ loc.label }}<strong>{{ Number(loc.amount.toFixed(4)) }} {{ unit }}</strong>
    </span>
  </div>
</template>
<style scoped>
.stock-locations { display: flex; flex-wrap: wrap; gap: 6px; justify-content: flex-start; }
.location { display: inline-flex; align-items: center; gap: 10px; border-radius: 6px; padding: 3px 9px; color: #075f53; background: #e7f7f1; overflow-wrap: anywhere; }
.virtual { color: #855009; background: #fff4dc; }
.low-stock { padding: 3px 8px; border-radius: 6px; color: #ad231f; background: #ffedea; }
strong { font-weight: 650; white-space: nowrap; font-variant-numeric: tabular-nums; }
</style>
