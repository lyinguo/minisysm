import { ref } from 'vue'
import { ElMessage } from 'element-plus'

function emptyFilters() {
  return { documentNumber: '', documentTypes: [] as string[], startDate: '', endDate: '' }
}

export type LedgerFilters = ReturnType<typeof emptyFilters>

export function useLedgerFilters() {
  const filters = ref(emptyFilters())
  function resetFilters() {
    filters.value = emptyFilters()
  }

  function readFilters() {
    const { documentNumber, documentTypes, startDate, endDate } = filters.value
    if (startDate && endDate && startDate > endDate) {
      ElMessage.warning('开始日期不能晚于结束日期')
      return
    }
    // Both ledgers compare storage codes. Transfers can be a single record or two legs.
    const codes = documentTypes.flatMap(type => type === 'swap' ? ['swap', 'swapOut', 'swapEnter'] : [type])
    return {
      documentNumber: documentNumber?.trim() || undefined,
      documentTypes: codes.length ? codes : undefined,
      startDate: startDate || undefined,
      endDate: endDate || undefined
    }
  }

  return { filters, resetFilters, readFilters }
}
