import { clearOrderCopy } from '@/views/sales/orderCopy'
import { useCommonStore } from './common'
import { useFinanceStore } from './finance'
import { usePurchaseStore, useSalesStore } from './purchase'
import { useTabStore } from './tab'

/** 仅在会话切换时调用，令牌续期不应清除在编单据。 */
export function resetWorkspace() {
  clearOrderCopy()
  useTabStore().reset()
  usePurchaseStore().$reset()
  useSalesStore().$reset()
  useCommonStore().$reset()
  const finance = useFinanceStore()
  finance.clearOtherIncomeData()
  finance.clearOtherExpenseData()
  finance.clearTradeExpenseData()
  finance.clearSettlementData()
  finance.resetDocumentFormData()
  finance.setFinanceItems([])
}
