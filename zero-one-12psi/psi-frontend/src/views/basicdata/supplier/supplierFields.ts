export interface Contact {
  name: string
  phone: string
  address: string
  remark: string
  isMain: boolean
  [field: string]: unknown
}

// Older suppliers may have a plain text note or one contact with a "tel" field.
// Keep the original bytes for saves that only change the supplier profile.
export function readContacts(raw: string): { rows: Contact[]; note: string } {
  if (!raw.trim()) return { rows: [], note: '' }
  try {
    const decoded = JSON.parse(raw)
    const rows = Array.isArray(decoded) ? decoded : [decoded]
    if (rows.every(item => item && typeof item === 'object' && !Array.isArray(item) &&
        ['name', 'phone', 'tel', 'address', 'remark', 'email'].some(key => key in item))) {
      return {
        rows: rows.map(item => ({
          ...item, name: item.name ?? '', phone: item.phone ?? item.tel ?? '',
          address: item.address ?? '', remark: item.remark ?? item.email ?? '',
          isMain: item.isMain === true || item.isMain === 1
        })),
        note: ''
      }
    }
  } catch {
    // Plain text is a supported legacy format.
  }
  return { rows: [], note: raw }
}

export function writeContacts(raw: string, contacts: Contact[], changed: boolean) {
  if (!changed) return raw
  return JSON.stringify(contacts.map(contact => ({
    ...contact, ...('tel' in contact ? { tel: contact.phone } : {})
  })))
}

export function ratePercent(value: number) {
  return Number((value > 1 ? value : value * 100).toFixed(2))
}

export function storedRate(original: number, percent: number) {
  return ratePercent(original) === percent ? original : percent / 100
}
