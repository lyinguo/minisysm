import { computed, h, ref, type Ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'

export type Row = Record<string, any>
type Candidate = { id: string; name: string; number: string }
type Supplier = Candidate & { enabled: number }
export const goodsId = (row: Row) => String(row.goodsId || row.key || '')

export function usePurchaseSupply(rows: Ref<Row[]>, writing: Ref<boolean>, error: Ref<string>) {
  const linking = ref(false)
  const saving = computed(() => writing.value || linking.value)
  const catalog = ref<Record<string, Supplier[]>>({})
  const catalogError = ref('')
  const loadingSupply = ref(false)
  const candidates = ref<Candidate[]>([])
  const canManage = ref(false)
  const supplyRow = ref<Row | null>(null)
  const activeSupply = (row: Row) =>
    (catalog.value[goodsId(row)] || []).filter((s) => Number(s.enabled) === 1)
  const validSupplier = (row: Row) => activeSupply(row).find((s) => s.id === row.supplierId)
  const missingSuppliers = computed(() => rows.value.filter((row) => !validSupplier(row)).length)
  const distinctGoods = computed(() => [...new Set(rows.value.map(goodsId))])
  const commonSupplier = computed(() => {
    const first = rows.value[0]?.supplierId
    return first && rows.value.every((row) => row.supplierId === first && validSupplier(row))
      ? first
      : undefined
  })
  const supplierOptions = computed(() => {
    const coverage = new Map<string, number>()
    for (const id of distinctGoods.value) {
      for (const supplier of catalog.value[id] || []) {
        if (supplier.enabled === 1) coverage.set(supplier.id, (coverage.get(supplier.id) || 0) + 1)
      }
    }
    return candidates.value
      .map((s) => ({
        ...s,
        value: s.id,
        label: s.name + (s.number ? ' · ' + s.number : ''),
        missing: distinctGoods.value.length - (coverage.get(s.id) || 0)
      }))
      .filter((s) => canManage.value || !s.missing)
      .sort((a, b) => a.missing - b.missing)
  })
  const coveredCount = computed(() => supplierOptions.value.filter(s => !s.missing).length)
  const supplierHint = computed(() => {
    if (catalogError.value) return '供货商加载失败'
    if (!supplierOptions.value.length) return '暂无共同供货商'
    return missingSuppliers.value ? '为全部商品选择供货商' : '已分行选择供货商'
  })
  let requestSequence = 0
  async function loadSupply(added: Row[] = [], preferred = '') {
    const request = ++requestSequence
    const goods = distinctGoods.value
    catalogError.value = ''
    if (!goods.length) {
      loadingSupply.value = false
      return
    }
    loadingSupply.value = true
    try {
      const result = await PurchaseOrderAPI.supplyCatalog(goods)
      if (request !== requestSequence) return
      if (result.code !== 10000 || !Array.isArray(result.data?.options))
        throw new Error(result.message || '供货关系加载失败')
      const links: Record<string, Supplier[]> = Object.fromEntries(goods.map((id) => [id, []]))
      const suppliers = new Map<string, Candidate>()
      for (const option of result.data.options) {
        const supplier = { id: option.id, name: option.name, number: option.number }
        suppliers.set(supplier.id, supplier)
        if (option.goods && links[option.goods])
          links[option.goods].push({ ...supplier, enabled: Number(option.enabled) })
      }
      canManage.value = result.data.canManage
      candidates.value = [...suppliers.values()]
      catalog.value = links
      for (const line of rows.value) {
        if (line.supplierId && !validSupplier(line)) selectSupplier(line, '')
        if (!added.includes(line) || line.supplierId) continue
        const choices = activeSupply(line)
        if (preferred && choices.some((s) => s.id === preferred)) selectSupplier(line, preferred)
        else if (choices.length === 1) selectSupplier(line, choices[0].id)
      }
    } catch (e) {
      if (request !== requestSequence) return
      catalogError.value = e instanceof Error ? e.message : '供货关系加载失败'
      catalog.value = {}
      candidates.value = []
      canManage.value = false
    } finally {
      if (request === requestSequence) loadingSupply.value = false
    }
  }
  async function applySupplier(id: string) {
    const supplier = supplierOptions.value.find((s) => s.id === id)
    if (!supplier || saving.value || loadingSupply.value) return
    const missing: string[] = []
    const disabled: string[] = []
    const names: string[] = []
    for (const goods of distinctGoods.value) {
      const link = catalog.value[goods]?.find((s) => s.id === id)
      if (link?.enabled === 1) continue
      const product = rows.value.find((row) => goodsId(row) === goods)!
      names.push(
        product.productName + '（' + product.productCode + '）' + (link ? ' · 已停用' : ' · 未关联')
      )
      missing.push(goods)
      if (link) disabled.push(goods)
    }
    if (missing.length) {
      if (!canManage.value) return
      linking.value = true
      try {
        await ElMessageBox.confirm(
          h('div', [
            h('p', '请确认「' + supplier.name + '」能供应以下 ' + missing.length + ' 种商品。'),
            h(
              'ul',
              { style: 'max-height:180px; overflow:auto; padding-left:20px; line-height:1.8' },
              names.map((name) => h('li', name))
            ),
            h(
              'p',
              '确认后将立即建立或恢复供货关系，后续采购也可使用，并为本次全部商品选用这家供货商。'
            )
          ]),
          '确认统一供货商',
          { confirmButtonText: '关联并统一选用', cancelButtonText: '取消', type: 'warning' }
        )
        const result = await PurchaseOrderAPI.linkSuppliers(id, missing, disabled)
        if (result.code !== 10000) throw new Error(result.message || '未能关联商品，请重新选择')
        await loadSupply()
      } catch (e) {
        if (e !== 'cancel' && e !== 'close') {
          ElMessage.error(e instanceof Error ? e.message : '关联失败，请检查权限并重试')
          await loadSupply()
        }
        return
      } finally {
        linking.value = false
      }
    }
    if (!rows.value.every((row) => activeSupply(row).some((s) => s.id === id))) {
      ElMessage.warning('供货关系已变化，请重新选择')
      return
    }
    rows.value.forEach((row) => selectSupplier(row, id))
    error.value = ''
  }
  function selectSupplier(row: Row, id: string) {
    row.supplierId = id || ''
    row.supplierName = activeSupply(row).find((s) => s.id === id)?.name || ''
  }
  function openSupply(row: Row) {
    supplyRow.value = row
  }
  async function choose(id: string) {
    const row = supplyRow.value
    if (!row) return
    supplyRow.value = null
    await loadSupply()
    if (!activeSupply(row).some((s) => s.id === id)) {
      error.value = catalogError.value || '供货关系已变化，请重新选择'
      return
    }
    selectSupplier(row, id)
    error.value = ''
  }

  return {
    catalog, catalogError, loadingSupply, canManage, supplyRow, activeSupply, validSupplier,
    missingSuppliers, distinctGoods, commonSupplier, supplierOptions, coveredCount, supplierHint,
    loadSupply, applySupplier, selectSupplier, openSupply, choose, linking, saving
  }
}
