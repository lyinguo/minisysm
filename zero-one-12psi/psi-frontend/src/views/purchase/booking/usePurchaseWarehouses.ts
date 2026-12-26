import { computed, onBeforeUnmount, onDeactivated, ref, shallowRef } from 'vue'
import { CommonAPI } from '@/apis/common/api'
import { invalidateOptions } from '@/apis/optionCache'
import { useOrderWarehouse } from './useOrderWarehouse'

export function usePurchaseWarehouses(
  scope: 'booking' | 'note',
  lines: Parameters<typeof useOrderWarehouse>[0]
) {
  const selection = useOrderWarehouse(lines)
  const { defaultWarehouse } = selection
  // A warehouse list can have thousands of entries. Build one index per response, shared by every line.
  const warehouseNames = shallowRef(new Map<string, string>())
  const warehouseOptions = computed(() =>
    Array.from(warehouseNames.value, ([value, label]) => ({ value, label }))
  )
  const warehouseError = ref('')
  const loadingWarehouses = ref(false)
  let sequence = 0
  const cancel = () => { sequence++ }
  onBeforeUnmount(cancel)
  onDeactivated(cancel)

  async function loadWarehouses() {
    const request = ++sequence
    loadingWarehouses.value = true
    warehouseError.value = ''
    try {
      const list = await CommonAPI.getWarehouseNameList(scope)
      if (request !== sequence) return
      const names = new Map<string, string>()
      for (const row of list) if (row.id && row.name) names.set(row.id, row.name)
      warehouseNames.value = names
      const current = defaultWarehouse.value
      if (current) {
        const name = names.get(current.id)
        if (!name) defaultWarehouse.value = undefined
        else if (name !== current.name) defaultWarehouse.value = { id: current.id, name }
      }
      for (const line of lines()) {
        if (!line.warehouseId) continue
        const name = names.get(line.warehouseId)
        if (!name) line.warehouseId = null
        line.warehouse = name || ''
      }
      if (!names.size) warehouseError.value = '暂无可用仓库，请核对仓库资料与权限。'
    } catch (error) {
      // A failed request does not prove a previously selected warehouse has been disabled.
      if (request === sequence) warehouseError.value = error instanceof Error ? error.message : '仓库加载失败'
    } finally {
      if (request === sequence) loadingWarehouses.value = false
    }
  }

  function retryWarehouses() {
    invalidateOptions()
    return loadWarehouses()
  }

  return { ...selection, warehouseNames, warehouseOptions, warehouseError, loadingWarehouses,
    loadWarehouses, retryWarehouses }
}
