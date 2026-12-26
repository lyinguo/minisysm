import { computed, nextTick, ref } from 'vue'

type AccountLine = { account: string; money?: number }
type CashEntry = { time: string; details: AccountLine[] }

export function useSettlementFields(form: CashEntry, partner: () => string) {
  const editor = ref<HTMLElement>()
  const attempted = ref(false)
  const errors = computed(() => {
    const fields = { time: false, partner: false, details: [] as { account: boolean; money: boolean }[] }
    if (!attempted.value) return fields
    fields.time = !form.time
    fields.partner = !partner()
    fields.details = form.details.map(line => ({
      account: !line.account,
      money: !Number.isFinite(line.money) || Number(line.money) <= 0 || Number(line.money) > 99999999.9999
    }))
    return fields
  })
  const invalid = computed(() => errors.value.time || errors.value.partner ||
    errors.value.details.some(row => row.account || row.money))
  function validate() {
    attempted.value = true
    if (!invalid.value) return true
    void nextTick(() => {
      const group = editor.value?.querySelector<HTMLElement>('.cash-error')
      if (!group) return
      group.scrollIntoView?.({ block: 'center', inline: 'nearest' })
      group.querySelector<HTMLInputElement>('input:not([type=hidden]):not([disabled])')?.focus({ preventScroll: true })
    })
    return false
  }
  return { editor, attempted, errors, invalid, validate }
}
