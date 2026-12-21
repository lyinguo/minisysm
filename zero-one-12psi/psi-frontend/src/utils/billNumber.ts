/** The identifier belongs to the draft. Saving, reopening or editing a draft must reuse it. */
export const BillPrefix = {
  OTHER_IN: 'QTRKD',
  OTHER_OUT: 'QTCKD',
  TRANSFER: 'DBD',
  INVENTORY_CHECK: 'KCPD'
} as const

export type BillPrefixType = 'CGDD' | 'CGD' | 'CGTHD' | 'XSDD' | 'XSD' | 'XSTHD'
  | 'SKD' | 'FKD' | 'HXD' | 'ZZD' | 'QTSRD' | 'QTZCD' | 'JS'
  | typeof BillPrefix[keyof typeof BillPrefix]

let lastTick = 0
const alphabet = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'
const pad = (n: number, length = 2) => String(n).padStart(length, '0')

/** Leave four positions for split purchase orders (-001 to -999) in VARCHAR(32). */
export function generateBillNumber(prefix: BillPrefixType): string {
  lastTick = Math.max(Date.now(), lastTick + 1)
  const now = new Date(lastTick)
  const time = [now.getFullYear(), pad(now.getMonth() + 1), pad(now.getDate()), pad(now.getHours()),
    pad(now.getMinutes()), pad(now.getSeconds()), pad(now.getMilliseconds(), 3)].join('')
  // Independent browsers can create a draft in the same millisecond.
  const bytes = crypto.getRandomValues(new Uint8Array(7))
  const suffix = Array.from(bytes, b => alphabet[b & 31]).join('')
  return prefix + time + suffix
}

export const generateBillNo = generateBillNumber
