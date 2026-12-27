<template>
  <div ref="entry" class="page-container">
    <el-alert v-if="pendingReview" type="success" :closable="false" :title="'采购草稿已保存 · ' + pendingReview.number">
      <el-button link type="primary" @click="openReceipt">去核对采购单</el-button>
    </el-alert>
    <el-alert v-if="supplierError" type="error" :closable="false" :title="supplierError">
      <el-button link @click="retrySuppliers">重新加载供应商</el-button>
    </el-alert>
    <el-alert v-if="warehouseError" type="error" :closable="false" :title="warehouseError">
      <el-button link @click="retryWarehouses">重新加载仓库</el-button>
    </el-alert>
    <div class="table-section">
      <div class="header-form">
        <div class="form-item" v-bind="fieldState(errors.supplier, 'receipt-supplier')">
          <label class="form-label required" for="receipt-vendor">供应商</label>
          <el-select-v2 id="receipt-vendor" v-model="supplierId" filterable clearable
            placeholder="选择送货的供应商" class="supplier-input" :loading="supplierLoading"
            :disabled="savingPurchase || supplierLoading || !!supplierError"
            :options="supplierChoices" @change="handleSupplierSelectChange" />
          <small v-if="errors.supplier" id="receipt-supplier">{{ errors.supplier }}</small>
        </div>
        <div class="form-item" v-bind="fieldState(errors.date, 'receipt-date')">
          <label class="form-label required" for="receipt-time">实收日期</label>
          <el-date-picker id="receipt-time" v-model="headerForm.documentDate" type="date" :disabled="savingPurchase"
            placeholder="选择实收日期" value-format="YYYY-MM-DD" :automatic-dropdown="!errors.date" />
          <small v-if="errors.date" id="receipt-date">{{ errors.date }}</small>
        </div>
        <div class="form-item">
          <label class="form-label" for="receipt-number">采购单号</label>
          <el-input id="receipt-number" readonly :title="headerForm.documentNumber"
            :model-value="headerForm.documentNumber" placeholder="自动生成" class="number-input" />
        </div>
      </div>

      <OrderItemsEmpty v-if="!hasProducts" :disabled="savingPurchase" @add="showProductPopup = true" />
      <template v-else>
        <div class="goods-toolbar">
          <strong>本次实收</strong>
          <el-select-v2 :options="warehouseChoices" :model-value="defaultWarehouse?.id" class="batch-warehouse"
            :disabled="savingPurchase || loadingWarehouses || !!warehouseError"
            filterable placeholder="统一入库仓库" aria-label="统一入库仓库" @change="assignWarehouse">
            <template #label="{ value }">{{ warehouseNames.get(value) || '请重新选仓' }}</template>
          </el-select-v2>
          <el-button v-if="tableData.length > 1" :disabled="savingPurchase" text @click="showTaxBatch = true">统一税率</el-button>
          <el-button v-if="separateCount && defaultWarehouse" type="primary" link
            :disabled="savingPurchase || loadingWarehouses || !!warehouseError"
            @click="selectDefault(defaultWarehouse, true)">另选仓库 {{ separateCount }} 行，全部改用此仓</el-button>
          <el-popover trigger="click" width="250">
            <template #reference><el-button text>更多列</el-button></template>
            <el-checkbox-group v-model="checkedColumns">
              <el-checkbox v-for="(label, key) in columnLabels" :key="key" :value="key">{{ label }}</el-checkbox>
            </el-checkbox-group>
          </el-popover>
          <el-button type="primary" plain :disabled="savingPurchase" @click="showProductPopup = true">添加商品</el-button>
        </div>
        <div class="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>商品 / 单位</th>
                <th v-for="key in visibleInfo" :key="key">{{ columnLabels[key] }}</th>
                <th class="required">入库仓库</th>
                <th v-for="field in numericFields" :key="field.key" :class="{ required: field.required }">
                  {{ field.key === 'quantity' ? '实收数量' : field.label }}
                </th>
                <th v-for="key in visibleAmounts" :key="key">{{ columnLabels[key] }}</th>
                <th>价税合计</th>
                <th v-if="checkedColumns.includes('remark')">备注</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in tableData" :key="index" class="receipt-line">
                <td class="product" v-bind="fieldState(errors.lines[index]?.product, 'receipt-product-' + index)">
                  {{ index + 1 }}. {{ row.productName }} · {{ row.unit }}
                  <small v-if="errors.lines[index]?.product" :id="'receipt-product-' + index">{{ errors.lines[index].product }}</small>
                </td>
                <td v-for="key in visibleInfo" :key="key" :data-label="columnLabels[key]">{{ row[key] || '—' }}</td>
                <td class="warehouse" data-label="入库仓库" v-bind="fieldState(errors.lines[index]?.warehouse, 'receipt-warehouse-' + index)">
                  <el-select-v2 :options="warehouseChoices" :model-value="row.warehouseId" filterable clearable placeholder="选择仓库"
                    :disabled="savingPurchase || loadingWarehouses || !!warehouseError"
                    :aria-label="'第 ' + (index + 1) + ' 行入库仓库'" @change="id => assignWarehouse(id, row)">
                    <template #label="{ value }">{{ warehouseNames.get(value) || '请重新选仓' }}</template>
                  </el-select-v2>
                  <small v-if="errors.lines[index]?.warehouse" :id="'receipt-warehouse-' + index">{{ errors.lines[index].warehouse }}</small>
                </td>
                <td v-for="field in numericFields" :key="field.key" class="numeric"
                  :data-label="field.key === 'quantity' ? '实收数量' : field.label"
                  v-bind="fieldState(errors.lines[index]?.[field.key], 'receipt-' + field.key + '-' + index)">
                  <el-input v-model="row[field.key]" inputmode="decimal" :disabled="savingPurchase" :placeholder="field.required ? field.name : '0'"
                    :aria-label="'第 ' + (index + 1) + ' 行' + field.name" @input="recalculate(row)" />
                  <small v-if="errors.lines[index]?.[field.key]" :id="'receipt-' + field.key + '-' + index">
                    {{ errors.lines[index][field.key] }}
                  </small>
                </td>
                <td v-for="key in visibleAmounts" :key="key" :data-label="columnLabels[key]">{{ row[key] }}</td>
                <td data-label="价税合计">{{ row.total }}</td>
                <td v-if="checkedColumns.includes('remark')" data-label="备注">
                  <el-input v-model="row.remark" :disabled="savingPurchase" placeholder="本行备注" />
                </td>
                <td><el-button type="danger" link :disabled="savingPurchase" @click="deleteRow(index)">移除</el-button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
      <el-dialog v-model="showTaxBatch" title="批量设置税率" width="min(320px, 95vw)">
        <el-input v-model="batchTax" inputmode="decimal" placeholder="请输入税率" />
        <template #footer>
          <el-button @click="showTaxBatch = false">取消</el-button>
          <el-button type="primary" @click="applyTaxBatch">应用到全部商品</el-button>
        </template>
      </el-dialog>
    </div>

    <section v-show="hasProducts" class="receipt-extras">
      <el-button link type="primary" :aria-expanded="extrasOpen" @click="toggleExtras">
        {{ extrasOpen ? '收起' : '填写' }}付款、费用和备注（选填）<span v-if="Number(paid)"> · 本次实付 {{ paid }} 元</span>
      </el-button>
      <DocumentForm v-if="extrasUsed" v-show="extrasOpen" ref="documentFormRef" :fields="purchaseOrderFields" :amount="documentNetAmount"
        :amount-precision="4" :computed-amounts="true" :settlement-limit="totalSum" :disabled="savingPurchase"
        :optional-fields="optionalFields" />
    </section>
    <footer v-if="hasProducts" class="entry-next">
      <div>
        <strong>{{ tableData.length }} 行商品 · <template v-if="totalSum !== documentNetAmount">未税 {{ documentNetAmount }} 元 · </template>价税合计 {{ totalSum }} 元</strong>
        <span role="status">{{ nextStep }}</span>
      </div>
      <el-button type="primary" :loading="savingPurchase" :disabled="choicesUnavailable" @click="handleSave">
        保存草稿并去核对
      </el-button>
    </footer>
    <OperationPopTable v-if="showProductPopup" @confirm="handleTableProductConfirm" @close="showProductPopup = false" />
  </div>
</template>

<script setup lang="ts">
import { usePageRevisit } from '@/composables/usePageRevisit'
import { tradeDocumentDefaults } from '@/utils/tradeDocumentDefaults'
import { purchaseSelectionRows, purchaseEntryPayload } from '@/utils/purchaseEntry'
import DocumentForm from '@/components/documentform/DocumentForm.vue'
import OrderItemsEmpty from '@/components/workspace/OrderItemsEmpty.vue'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import { ref, shallowRef, reactive, computed, onMounted, onBeforeUnmount, onDeactivated, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { useEntryDraft } from '@/composables/useEntryDraft'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { ElMessage } from 'element-plus'
import { usePurchaseStore } from '@/stores/purchase'
import { PurchaseNoteAPI } from '@/apis/purchase/purchaseOrder'
import { usePurchaseWarehouses } from '../booking/usePurchaseWarehouses'
import { amountLimit, amounts, numericError, numericFields, fieldState, locateError } from '../purchaseFields'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'
import { invalidateOptions } from '@/apis/optionCache'

const supplierOptions = shallowRef<Array<{ id: string; name: string; code: string }>>([])
const supplierError = ref('')
let supplierRequest = 0
const supplierLoading = ref(false)
const supplierChoices = computed(() => supplierOptions.value.map(item => ({
  value:item.id, label:item.code ? `${item.name} (${item.code})` : item.name
})))
const supplierId = ref<string | null>(null)

async function loadSupplierOptions() {
  const request = ++supplierRequest
  supplierError.value = ''
  supplierLoading.value = true
  try {
    const result = await PurchaseOrderAPI.eligibleSuppliers()
    if (request !== supplierRequest) return
    if (result.code !== 10000 || !Array.isArray(result.data)) throw new Error(result.message || '加载供应商失败')
    const rows = result.data
    supplierOptions.value = rows
      .map((row: any) => ({
        id: String(row.id ?? ''),
        name: row.name || '',
        code: row.number || row.code || ''
      }))
      .filter((item) => item.id)
    if (supplierId.value) {
      const selected = supplierOptions.value.find(item => item.id === supplierId.value)
      headerForm.supplier = selected?.name || ''
      if (!selected) supplierId.value = null
    }
    if (!supplierOptions.value.length) supplierError.value = '暂无可用供应商，请检查供货关系和组织权限。'
  } catch (error) {
    if (request === supplierRequest) supplierError.value = error instanceof Error ? error.message : '加载供应商失败'
  } finally {
    if (request === supplierRequest) supplierLoading.value = false
  }
}

function retrySuppliers() {
  invalidateOptions()
  return loadSupplierOptions()
}

function handleSupplierSelectChange(id: string | null) {
  const found = supplierOptions.value.find((item) => item.id === id)
  headerForm.supplier = found?.name || ''
  supplierId.value = id || null
  persistDraft()
}

const entry = ref<HTMLElement>()
const extrasOpen = ref(false)
const extrasUsed = ref(false)
const router = useRouter()
const openDocument = useDocumentNavigation()
const purchaseStore = usePurchaseStore()
const documentFormRef = ref<InstanceType<typeof DocumentForm> | null>(null)
const purchaseOrderFields = [
  'paidAmount', 'documentFee', 'settlementAccount',
  'relatedPerson', 'logistics', 'remarks'
]
const paid = computed(() => documentFormRef.value?.formdata.paidAmount || 0)
const headerForm = reactive({ supplier: '', ...tradeDocumentDefaults('purchase') })
const optionalFields = computed(() => [
  'paidAmount', 'documentFee', 'relatedPerson', 'logistics', ...(Number(paid.value) > 0 ? [] : ['settlementAccount'])
])
function toggleExtras() {
  extrasOpen.value = !extrasOpen.value
  extrasUsed.value = true
}
type ReceiptLine = ReturnType<typeof purchaseSelectionRows>[number]
const tableData = ref<ReceiptLine[]>([])
const { defaultWarehouse, separateCount, selectDefault, restoreWarehouse, warehouseNames,
  warehouseOptions: warehouseChoices, warehouseError, loadingWarehouses, loadWarehouses, retryWarehouses } =
  usePurchaseWarehouses('note', () => tableData.value)
const choicesUnavailable = computed(() =>
  supplierLoading.value || loadingWarehouses.value || !!supplierError.value || !!warehouseError.value
)
const hasProducts = computed(() => tableData.value.length > 0)
const showProductPopup = ref(false)
const savingPurchase = ref(false)
const attempted = ref(false)
const showTaxBatch = ref(false)
const batchTax = ref('')
const columnLabels: Record<string, string> = {
  productCode: '商品编号', spec: '规格型号', attr: '辅助属性',
  amount: '未税金额', taxAmount: '税额', remark: '备注'
}
const checkedColumns = ref<string[]>([])
const visibleInfo = computed(() => (['productCode', 'spec', 'attr'] as const).filter(key => checkedColumns.value.includes(key)))
const visibleAmounts = computed(() => (['amount', 'taxAmount'] as const).filter(key => checkedColumns.value.includes(key)))

function sumField(key: 'total' | 'amount') {
  return Number(tableData.value.reduce((sum, row) => sum + row[key], 0).toFixed(4))
}
const totalSum = computed(() => sumField('total'))
const documentNetAmount = computed(() => sumField('amount'))
function recalculate(row: ReceiptLine) {
  const { net, tax, total } = amounts(row)
  Object.assign(row, { amount: net, taxAmount: tax, total })
}

function assignWarehouse(id: string, line?: ReceiptLine) {
  const name = warehouseNames.value.get(id)
  if (line) {
    line.warehouseId = name ? id : null
    line.warehouse = name || ''
  } else if (name) {
    selectDefault({ id, name })
  }
}

function applyTaxBatch() {
  const error = numericError(batchTax.value, numericFields[2])
  if (error || !batchTax.value.trim()) return ElMessage.warning(error || '请填写税率')
  tableData.value.forEach(row => {
    row.taxRate = Number(batchTax.value)
    recalculate(row)
  })
  showTaxBatch.value = false
}

function handleTableProductConfirm(selected: Record<string, unknown>[]) {
  if (!selected.length || savingPurchase.value) return
  const additions = purchaseSelectionRows(selected, {
    warehouse: defaultWarehouse.value?.name, warehouseId: defaultWarehouse.value?.id
  })
  additions.forEach(recalculate)
  tableData.value.push(...additions)
  showProductPopup.value = false
  persistDraft()
}

function deleteRow(index: number) {
  tableData.value.splice(index, 1)
  if (!hasProducts.value) attempted.value = false
  persistDraft()
}

function persistDraft() {
  if (!hasProducts.value && !supplierId.value) {
    purchaseStore.clearPurchaseOrderData()
    return
  }
  purchaseStore.savePurchaseOrderData({
    headerForm: { ...headerForm, supplierId: supplierId.value || '', defaultWarehouseId: defaultWarehouse.value?.id },
    tableData: tableData.value.map(row => ({ ...row })),
    isAudited: false, isChecked: false
  })
}

function restoreDraftFromStore() {
  const saved = purchaseStore.getPurchaseOrderData
  if (!saved) return
  headerForm.supplier = saved.headerForm.supplier || ''
  headerForm.documentDate = saved.headerForm.documentDate || headerForm.documentDate
  headerForm.documentNumber = saved.headerForm.documentNumber || headerForm.documentNumber
  supplierId.value = saved.headerForm.supplierId || null
  tableData.value = saved.tableData.filter(item => item.productName).map(item => ({ ...item }))
  tableData.value.forEach(recalculate)
  restoreWarehouse(saved.headerForm.defaultWarehouseId)
}

type LineErrors = Partial<Record<'product' | 'warehouse' | typeof numericFields[number]['key'], string>>
const errors = computed(() => {
  const result: { supplier?: string; date?: string; lines: LineErrors[] } = { lines: [] }
  if (!attempted.value) return result
  if (!supplierOptions.value.some(option => option.id === supplierId.value)) result.supplier = '请选择有效供应商'
  if (!headerForm.documentDate) result.date = '请选择实收日期'
  result.lines = tableData.value.map(row => {
    const invalid: LineErrors = {}
    if (!(row.goodsId || row.key) || !row.unit) invalid.product = '请重新添加商品并检查单位'
    if (!warehouseNames.value.has(row.warehouseId)) invalid.warehouse = '请选择入库仓库'
    for (const field of numericFields) {
      const message = numericError(row[field.key], field)
      if (message) invalid[field.key] = message
    }
    if (row.total > amountLimit) invalid.quantity = '本行金额过大，请核对数量和单价'
    return invalid
  })
  return result
})
const hasErrors = computed(() => errors.value.supplier || errors.value.date || errors.value.lines.some(row => Object.keys(row).length))
const nextStep = computed(() => {
  if (loadingWarehouses.value || supplierLoading.value) return '正在核对供应商和入库仓库…'
  if (warehouseError.value || supplierError.value) return '请先重新加载供应商或仓库。'
  if (hasErrors.value) return '请补全标红的内容，再保存。'
  if (!supplierId.value) return '请选择供应商。'
  if (!headerForm.documentDate) return '请选择实收日期。'
  if (tableData.value.some(row => !row.warehouseId)) return '请选择入库仓库，可整单选一次。'
  return '保存后核对本次实收数量，审核后才会入库。'
})

const pendingReview = ref<{ number: string; receipt: string }>()
async function openReceipt() {
  const query = pendingReview.value
  if (!query) return
  try {
    const failure = await openDocument({ path: '/purchase-order-report', query })
    const actual = router.currentRoute.value
    if (!failure && (openDocument.inPlace || (actual.path === '/purchase-order-report' && actual.query.receipt === query.receipt))) {
      pendingReview.value = undefined
      return
    }
  } catch {
    // The purchase draft is already persisted. Retrying navigation must not write it again.
  }
  ElMessage.warning('草稿已保存，请重试“去核对采购单”或到采购单列表查找 ' + query.number)
}

async function handleSave() {
  if (savingPurchase.value || choicesUnavailable.value || !hasProducts.value) return
  attempted.value = true
  if (hasErrors.value) {
    await locateError(entry)
    return
  }
  const form = documentFormRef.value
  savingPurchase.value = true
  try {
    if (form && !(await form.validateAndFocus()).valid) {
      if (!extrasOpen.value) {
        extrasOpen.value = true
        await nextTick()
        await form.validateAndFocus()
      }
      return
    }
    const payload = purchaseEntryPayload(headerForm, String(supplierId.value || ''), tableData.value, form?.formdata || {})
    const response = await PurchaseNoteAPI.addPurchaseNote(payload)
    if (response.code !== 10000 || !response.data) throw new Error(response.message || '采购草稿保存失败')
    pendingReview.value = { number: payload.purchaseNoteBuyDTO.number, receipt: String(response.data) }
    purchaseStore.clearPurchaseOrderData()
    supplierId.value = null
    defaultWarehouse.value = undefined
    attempted.value = false
    batchTax.value = ''
    extrasOpen.value = false
    extrasUsed.value = false
    headerForm.supplier = ''
    Object.assign(headerForm, tradeDocumentDefaults('purchase'))
    tableData.value = []
    ElMessage.success('采购草稿已保存，请核对到货信息')
    if (router.currentRoute.value.path === '/purchase-order') await openReceipt()
  } catch (error) {
    if (form) extrasOpen.value = true
    ElMessage.error(error instanceof Error ? error.message : '采购草稿保存失败')
  }
  finally { savingPurchase.value = false }
}

// Restore once before any network response. Revisits only revalidate choices.
restoreDraftFromStore()
useEntryDraft('purchase-order', !openDocument.embedded,
  () => !hasProducts.value && !supplierId.value ? null : ({
    rows: tableData.value, supplier: supplierId.value, number: headerForm.documentNumber,
    date: headerForm.documentDate, warehouse: defaultWarehouse.value?.id
  }),
  draft => {
    if (hasProducts.value || !draft.number || draft.rows.length > 200) return false
    supplierId.value = draft.supplier
    headerForm.documentNumber = draft.number
    headerForm.documentDate = draft.date
    tableData.value = draft.rows
    tableData.value.forEach(recalculate)
    restoreWarehouse(draft.warehouse)
    return true
  })

const refreshChoices = () => Promise.all([loadSupplierOptions(), loadWarehouses()])
usePageRevisit(refreshChoices)
onMounted(refreshChoices)
onDeactivated(() => {
  supplierRequest++
  showProductPopup.value = false
  showTaxBatch.value = false
})
onBeforeUnmount(() => {
  supplierRequest++
  persistDraft()
})
</script>

<style scoped>
.table-wrapper {
  max-height: 500px;
  overflow: auto;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  background-color: white;
}
table { width: 100%; border-spacing: 0; font-size: 14px; text-align: left; }
th, td { padding: 10px; border-bottom: 1px solid var(--el-border-color-lighter); }
th { position: sticky; top: 0; background: var(--el-fill-color-light); z-index: 2; white-space: nowrap; }
td { overflow-wrap: anywhere; }
.product { min-width: 135px; font-weight: 600; }
.warehouse { min-width: 150px; }
.numeric { width: 13%; min-width: 100px; }
.goods-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin: 18px 0 10px;
}
.goods-toolbar strong { margin-right: auto; }
.goods-toolbar .batch-warehouse { width: 176px; }
.goods-toolbar .el-button + .el-button { margin-left: 0; }
.receipt-extras { background: var(--el-bg-color); padding: 12px 20px; }

.required::before { content: '* '; color: var(--el-color-danger); }
.field-error :deep(.el-input__wrapper),
.field-error :deep(.el-select__wrapper),
.field-error :deep(.el-select-v2__wrapper) {
  box-shadow: 0 0 0 1px var(--el-color-danger) inset;
  background: var(--el-color-danger-light-9);
}
.field-error small { display: block; color: var(--el-color-danger); line-height: 1.5; grid-column: 2; }
.page-container {
  padding: 20px;
  display: flex;
  flex-direction: column;
}

.table-section {
  background-color: white;
  border-radius: 8px 8px 0 0; /* 只保留顶部圆角 */
  padding: 20px;
  padding-bottom: 10px; /* 减少底部内边距 */
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.entry-next {
  position: sticky;
  bottom: 0;
  z-index: 4;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 14px 18px;
  border-top: 1px solid var(--el-border-color-light);
  border-radius: 0 0 8px 8px;
  background: var(--el-bg-color);
}
.entry-next span {
  display: block;
  margin-top: 4px;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

.header-form {
  margin-bottom: 14px;
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: flex-start;
  flex: 1;
}

/* 单个表单项 */
.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

/* 表单标签 */
.form-label {
  font-size: 13px;
  color: #606266;
  font-weight: 500;
  white-space: nowrap;
}

/* 供应商输入框 */
.supplier-input {
  width: 240px;
}

.number-input {
  width: 270px;
}

@media (max-width: 1280px) {
  .header-form { flex-wrap: wrap; gap: 10px; min-width: 0; }
}
@media (max-width: 720px) {
  .page-container { padding: 0; }
  .table-section { padding: 14px; }
  .page-container, .table-section { min-width: 0; max-width: 100%; box-sizing: border-box; }
  .header-form { display: grid; grid-template-columns: minmax(0, 1fr); }
  .form-item { min-width: 0; display: grid; grid-template-columns: 64px minmax(0,1fr); }
  .form-item > :not(label) { width: 100% !important; min-width: 0; }
  .goods-toolbar .batch-warehouse { width: 100%; }
  .table-wrapper { max-height: none; }
  table, tbody { display: block; }
  thead { display: none; }
  .receipt-line { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .receipt-line td { width: auto; min-width: 0; }
  .product, .warehouse { grid-column: 1 / -1; }
  .product { background: var(--el-fill-color-light); }
  td[data-label]::before { content: attr(data-label); display: block; margin-bottom: 5px; font-size: 13px; }
  .entry-next .el-button { width: 100%; }
}

</style>
