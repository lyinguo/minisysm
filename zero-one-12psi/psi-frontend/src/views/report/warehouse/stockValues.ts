/** A missing value on the opposite side of a stock movement is different from a real zero. */
export function stockValue(value: unknown): number | null {
  if (typeof value !== 'number' && typeof value !== 'string') return null
  if (typeof value === 'string' && !value.trim()) return null
  const result = Number(value)
  return Number.isFinite(result) ? result : null
}

const display = new Intl.NumberFormat('zh-CN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
  useGrouping: false
})

export function formatStockValue(value: number | null | undefined): string {
  return value == null || !Number.isFinite(value) ? '—' : display.format(value)
}
