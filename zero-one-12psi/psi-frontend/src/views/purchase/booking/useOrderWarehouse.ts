import { computed, ref } from 'vue'

interface Line {
  warehouseId?: string | null
  warehouse?: string
}
interface Warehouse {
  id: string
  name: string
}

export function useOrderWarehouse(lines: () => Line[]) {
  const defaultWarehouse = ref<Warehouse>()
  const isSeparate = (line: Line) =>
    !!defaultWarehouse.value && !!line.warehouseId && line.warehouseId !== defaultWarehouse.value.id
  const separateCount = computed(() => lines().filter(isSeparate).length)

  // Saved orders store the actual warehouse per line. Never guess a default for mixed orders.
  function restoreWarehouse(cachedId?: string) {
    const rows = lines()
    const first = rows[0]?.warehouseId
    const id = cachedId || (first && rows.every(row => row.warehouseId === first) ? first : '')
    defaultWarehouse.value = id
      ? { id, name: rows.find(row => row.warehouseId === id)?.warehouse || '' }
      : undefined
  }

  function assign(line: Line, warehouse: Warehouse) {
    line.warehouseId = warehouse.id
    line.warehouse = warehouse.name
  }

  function selectDefault(warehouse: Warehouse, replaceAll = false) {
    if (!warehouse.id) return
    for (const line of lines()) {
      if (replaceAll || !isSeparate(line)) assign(line, warehouse)
    }
    defaultWarehouse.value = warehouse
  }

  function selectLine(line: Line, warehouse: Warehouse) {
    if (!warehouse.id) return
    if (!defaultWarehouse.value && !lines().some(row => row.warehouseId)) {
      selectDefault(warehouse)
    } else {
      assign(line, warehouse)
    }
  }

  return { defaultWarehouse, isSeparate, separateCount, restoreWarehouse, selectDefault, selectLine }
}
