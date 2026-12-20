<template>
  <section class="purchase-entry" aria-label="按商品供应商采购">
    <section ref="savedPanel" v-if="saved.length" class="panel" aria-label="已生成采购订单">
      <div class="bar">
        <h3>本次已保存 {{ saved.length }} 张订单</h3>
        <el-button link type="primary" @click="router.push('/purchase-booking-report')"
          >查看全部订单</el-button
        >
      </div>
      <div v-for="order in saved" :key="order.id" class="saved-row">
        <div>
          <strong>{{ order.supplierName }}</strong
          ><small>{{ order.number }}</small>
        </div>
        <span>{{ order.lineCount }} 行 · 含税 {{ order.total.toFixed(4) }} 元</span>
        <el-tag :type="order.submitted ? 'warning' : 'info'">{{
          order.submitted ? '待审核' : '未审核'
        }}</el-tag>
        <OrderSubmission
          :id="order.id"
          :number="order.number"
          :supplier="order.supplierName"
          :version="order.version"
          :submitted="order.submitted"
          @changed="(value) => Object.assign(order, value)"
        />
      </div>
    </section>

    <section class="panel">
      <el-form class="entry-header" :disabled="saving">
        <el-form-item label="本次采购编号">
          <el-input v-model="header.documentNumber" maxlength="28" placeholder="本次采购编号" />
        </el-form-item>
        <el-form-item label="单据日期">
          <el-date-picker
            v-model="header.documentDate"
            value-format="YYYY-MM-DD"
            type="date"
            placeholder="单据日期"
          />
        </el-form-item>
        <el-form-item label="到货日期">
          <el-date-picker
            v-model="header.arrivalDate"
            value-format="YYYY-MM-DD"
            type="date"
            placeholder="到货日期"
          />
        </el-form-item>
      </el-form>
      <div class="bar goods-title">
        <h3>
          采购明细 <small>{{ rows.length }} 行</small>
        </h3>
        <el-button type="primary" :disabled="saving" @click="productsOpen = true"
          >添加商品</el-button
        >
        <el-button :disabled="saving" @click="router.push('/purchase-booking-report')"
          >查询采购订单</el-button
        >
      </div>
      <div class="line-grid headings" aria-hidden="true">
        <span>商品 / 单位</span><span>本行供应商</span><span>入库仓库</span> <span>单价</span
        ><span>数量</span><span>税率 %</span><span>未税金额</span><span>价税合计</span
        ><span>操作</span>
      </div>
      <div v-if="!rows.length" class="empty">点击「添加商品」开始录入，保存后可逐单提交审批。</div>
      <div v-for="(row, index) in rows" :key="index" class="line-grid line">
        <div class="product">
          <strong>{{ index + 1 }}. {{ row.productName }}</strong>
          <small>{{ row.productCode }} · {{ row.unit }}</small>
        </div>
        <div class="supplier">
          <span class="field-label">本行供应商</span>
          <div class="supplier-tools">
            <el-button v-if="supplyError[goodsId(row)]" type="danger" plain @click="loadSupply(row)"
              >加载失败，重试</el-button
            >
            <span v-else-if="!catalog[goodsId(row)]">加载中…</span>
            <template v-else-if="activeSupply(row).length">
              <el-select
                v-model="row.supplierId"
                placeholder="请选择供货商"
                :disabled="saving"
                filterable
                clearable
                aria-label="本行供应商"
                @change="(id) => selectSupplier(row, id)"
              >
                <el-option
                  v-for="supplier in activeSupply(row)"
                  :key="supplier.id"
                  :label="supplier.name"
                  :value="supplier.id"
                  >{{ supplier.name }} · {{ supplier.number }}</el-option
                >
              </el-select>
              <el-button link type="primary" :disabled="saving" @click="openSupply(row)"
                >管理</el-button
              >
            </template>
            <el-button v-else type="primary" plain :disabled="saving" @click="openSupply(row)"
              >＋ 关联供货商</el-button
            >
          </div>
        </div>
        <div class="warehouse">
          <span class="field-label">入库仓库</span>
          <el-select-v2
            v-model="row.warehouseId"
            :options="warehouseOptions"
            placeholder="选择仓库"
            filterable
            :disabled="saving"
            aria-label="入库仓库"
          />
        </div>
        <div>
          <span class="field-label">单价</span>
          <el-input-number
            v-model="row.price"
            :min="0"
            :precision="4"
            :controls="false"
            aria-label="单价"
            :disabled="saving"
          />
        </div>
        <div>
          <span class="field-label">数量</span>
          <el-input-number
            v-model="row.quantity"
            :min="0.0001"
            :precision="4"
            :controls="false"
            aria-label="数量"
            :disabled="saving"
          />
        </div>
        <div>
          <span class="field-label">税率 %</span>
          <el-input-number
            v-model="row.taxRate"
            :min="0"
            :max="100"
            :precision="2"
            :controls="false"
            aria-label="税率"
            :disabled="saving"
          />
        </div>
        <div class="amount">
          <span class="field-label">未税金额</span>{{ amounts(row).net.toFixed(4) }}
        </div>
        <div class="amount">
          <span class="field-label">价税合计</span
          ><strong>{{ amounts(row).total.toFixed(4) }}</strong>
        </div>
        <el-button link type="danger" :disabled="saving" @click="rows.splice(index, 1)"
          >移除</el-button
        >
      </div>
      <div v-if="warehouseError" class="error">
        {{ warehouseError }} <el-button link @click="loadWarehouses">重新加载仓库</el-button>
      </div>
      <el-input
        v-model="header.remarks"
        class="notes"
        maxlength="256"
        placeholder="采购备注（可选）"
        :disabled="saving"
      />
      <div v-if="missingSuppliers" class="warning">
        还有
        {{
          missingSuppliers
        }}
        行未选供货商。没有可选项时，请点击该行「关联供货商」，确认对方能供应这个商品。
      </div>
    </section>

    <section class="panel split-preview" aria-label="拆单预览">
      <div class="bar">
        <h3>
          拆单预览 <small>{{ groups.length }} 张订单</small>
        </h3>
        <el-button :loading="saving" type="primary" @click="save">按供应商拆单保存</el-button>
      </div>
      <p v-if="!groups.length">
        同一家供应商的商品会合并成一张订单。保存后，每张订单都可以单独提交审批。
      </p>
      <p v-for="(group, index) in groups" :key="group.id">
        {{ header.documentNumber }}-{{ String(index + 1).padStart(3, '0') }} · {{ group.name }} ·
        {{ group.rows.length }} 行 · 含税 {{ group.total.toFixed(4) }} 元
      </p>
      <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
    </section>
    <OperationPopTable v-if="productsOpen" @confirm="addProducts" @close="productsOpen = false" />
    <el-dialog
      v-model="supplyOpen"
      title="选择供货商"
      width="min(690px,94vw)"
      destroy-on-close
      :close-on-click-modal="false"
      :show-close="!linking"
      :close-on-press-escape="!linking"
    >
      <template v-if="supplyRow">
        <strong>{{ supplyRow.productName }} · {{ supplyRow.productCode }}</strong>
        <p>
          仅列出本组织和公共供应商。确认能供货后，点击「关联并选用」，下次采购该商品时就可以直接选择。
        </p>
        <el-input v-model="keyword" clearable placeholder="按供应商名称或编号搜索" />
        <el-alert v-if="linkError" :title="linkError" type="error" :closable="false" />
        <el-table
          v-loading="loadingLinks"
          :data="optionsPage"
          max-height="340"
          empty-text="没有可选供应商，请核对搜索条件和供应商所属组织"
        >
          <el-table-column prop="name" label="供应商" min-width="145" />
          <el-table-column prop="number" label="编号" min-width="100" />
          <el-table-column label="供货关系" width="90">
            <template #default="{ row }">{{
              row.enabled == null ? '未关联' : row.enabled ? '已关联' : '已停用'
            }}</template>
          </el-table-column>
          <el-table-column label="操作" width="142" align="center">
            <template #default="{ row }">
              <el-button type="primary" link :disabled="linking" @click="choose(row)">
                {{ row.enabled == null ? '关联并选用' : row.enabled ? '选用' : '启用并选用' }}
              </el-button>
              <el-button
                v-if="row.enabled"
                link
                type="danger"
                :disabled="linking"
                @click="disable(row)"
                >停用</el-button
              >
            </template>
          </el-table-column>
        </el-table>
        <el-pagination
          v-if="filteredOptions.length > pageSize"
          v-model:current-page="supplyPage"
          :page-size="pageSize"
          :total="filteredOptions.length"
          layout="total, prev, pager, next"
          small
        />
      </template>
      <template #footer>
        <el-button :disabled="linking" @click="goManage">供应商资料</el-button>
        <el-button :disabled="linking" @click="supplyOpen = false">关闭</el-button>
      </template>
    </el-dialog>
  </section>
</template>
<script setup lang="ts">
import { usePageRevisit } from '@/composables/usePageRevisit'
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { usePurchaseStore } from '@/stores/purchase'
import { CommonAPI } from '@/apis/common/api'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'
import { purchaseSelectionRows } from '@/utils/purchaseEntry'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import OrderSubmission from './OrderSubmission.vue'
import { ElMessageBox } from 'element-plus'
type Row = Record<string, any>
type Supplier = { id: string; name: string; number: string; enabled: number }
const router = useRouter(),
  store = usePurchaseStore()
const today = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const newNumber = () => `CG${Date.now()}${Math.random().toString(36).slice(2, 7)}`
const cached = store.getPurchaseBookData
// Restore before the workspace can remount this page; never copy the old header supplier onto rows.
const header = reactive({
  documentNumber: cached?.headerForm.documentNumber || newNumber(),
  documentDate: cached?.headerForm.documentDate || today(),
  arrivalDate: cached?.headerForm.arrivalDate || today(),
  remarks: cached?.headerForm.remarks || ''
})
const rows = ref<Row[]>(
  cached?.tableData.filter((row) => row.productName).map((row) => ({ ...row })) || []
)
const savedPanel = ref<HTMLElement>()
const productsOpen = ref(false),
  saving = ref(false),
  error = ref(''),
  warehouseError = ref('')
const warehouses = ref<Array<{ id: string; name: string }>>([])
const warehouseOptions = computed(() =>
  warehouses.value.map((w) => ({ value: w.id, label: w.name }))
)
const catalog = reactive<Record<string, Supplier[]>>({}),
  supplyError = reactive<Record<string, string>>({})
type Option = Omit<Supplier, 'enabled'> & { enabled?: number | null }
const supplyOpen = ref(false),
  supplyRow = ref<Row | null>(null),
  linking = ref(false),
  linkError = ref('')
const options = ref<Option[]>([]),
  keyword = ref(''),
  loadingLinks = ref(false)
const filteredOptions = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  if (!query) return options.value
  return options.value.filter((s) =>
    [s.name, s.number].some((value) => value?.toLowerCase().includes(query))
  )
})
const pageSize = 10
const supplyPage = ref(1)
const optionsPage = computed(() =>
  filteredOptions.value.slice((supplyPage.value - 1) * pageSize, supplyPage.value * pageSize)
)
watch(keyword, () => {
  supplyPage.value = 1
})
const saved = ref<
  Array<{
    id: string
    number: string
    lineCount: number
    supplierName: string
    total: number
    version: string
    submitted: boolean
  }>
>([])
const goodsId = (row: Row) => String(row.goodsId || row.key || '')
const round = (value: number) => Number(value.toFixed(4))
function amounts(row: Row) {
  const gross = round(Number(row.price) * Number(row.quantity)),
    discount = round((gross * Number(row.discount || 0)) / 100),
    net = round(gross - discount),
    tax = round((net * Number(row.taxRate || 0)) / 100)
  return { net, tax, total: round(net + tax), discount }
}
const activeSupply = (row: Row) =>
  (catalog[goodsId(row)] || []).filter((s) => Number(s.enabled) === 1)
const validSupplier = (row: Row) => activeSupply(row).find((s) => s.id === row.supplierId)
const missingSuppliers = computed(() => rows.value.filter((row) => !validSupplier(row)).length)
const groups = computed(() => {
  const result = new Map<string, { id: string; name: string; rows: Row[]; total: number }>()
  rows.value.forEach((row) => {
    const supplier = validSupplier(row)
    if (!supplier) return
    const group = result.get(supplier.id) || {
      id: supplier.id,
      name: supplier.name,
      rows: [],
      total: 0
    }
    group.rows.push(row)
    group.total = round(group.total + amounts(row).total)
    result.set(supplier.id, group)
  })
  return [...result.values()]
})
function persist() {
  store.savePurchaseBookData({
    headerForm: { ...header, supplier: '', supplierId: '' },
    tableData: rows.value.map((row) => ({ ...row })),
    isAudited: false
  })
}
watch([header, rows], persist, { deep: true, flush: 'sync' })
async function loadWarehouses() {
  try {
    warehouseError.value = ''
    warehouses.value = await CommonAPI.getWarehouseNameList()
  } catch (e) {
    warehouseError.value = e instanceof Error ? e.message : '仓库加载失败'
  }
}
const requests = new Map<string, number>()
async function loadSupply(row: Row, newlyAdded: Row[] = []) {
  const id = goodsId(row)
  const current = (requests.get(id) || 0) + 1
  requests.set(id, current)
  try {
    supplyError[id] = ''
    const result = await PurchaseOrderAPI.supply(id)
    if (result.code !== 10000 || !Array.isArray(result.data))
      throw new Error(result.message || '供货关系加载失败')
    if (requests.get(id) !== current) return
    catalog[id] = result.data
    const active = activeSupply(row)
    for (const line of rows.value.filter((item) => goodsId(item) === id)) {
      if (line.supplierId && !validSupplier(line)) selectSupplier(line, '')
      if (active.length === 1 && newlyAdded.includes(line) && !line.supplierId)
        selectSupplier(line, active[0].id)
    }
  } catch (e) {
    if (requests.get(id) !== current) return
    catalog[id] = []
    supplyError[id] = e instanceof Error ? e.message : '供货关系加载失败'
  }
}
function addProducts(products: Row[]) {
  const start = rows.value.length
  rows.value.push(...purchaseSelectionRows(products))
  productsOpen.value = false
  const added = rows.value.slice(start)
  new Map(added.map((line) => [goodsId(line), line])).forEach((row) => void loadSupply(row, added))
}
function selectSupplier(row: Row, id: string) {
  row.supplierId = id || ''
  row.supplierName = activeSupply(row).find((s) => s.id === id)?.name || ''
}
let optionRequest = 0
async function openSupply(row: Row) {
  const current = ++optionRequest
  supplyRow.value = row
  supplyPage.value = 1
  keyword.value = ''
  linkError.value = ''
  options.value = []
  supplyOpen.value = true
  loadingLinks.value = true
  try {
    const result = await PurchaseOrderAPI.supplyOptions(goodsId(row))
    if (current !== optionRequest) return
    if (result.code === 403)
      throw new Error('当前账号不能维护供货关系，请联系有权限的同事关联商品和供应商。')
    if (result.code !== 10000 || !Array.isArray(result.data))
      throw new Error(result.message || '供应商加载失败')
    options.value = result.data
  } catch (e) {
    if (current === optionRequest)
      linkError.value = e instanceof Error ? e.message : '请检查供货关系管理权限或重试'
  } finally {
    if (current === optionRequest) loadingLinks.value = false
  }
}
function goManage() {
  persist()
  supplyOpen.value = false
  void router.push('/supplier-manage')
}
async function disable(supplier: Option) {
  try {
    await ElMessageBox.confirm(
      `停用后，本组织将不能再向「${supplier.name}」采购该商品，未审核订单也会受到影响。确认停用？`,
      '停用供货关系',
      { type: 'warning' }
    )
  } catch {
    return
  }
  await changeSupply(supplier, false)
}
async function choose(supplier: Option) {
  if (!supplyRow.value) return
  if (!supplier.enabled || !activeSupply(supplyRow.value).some((item) => item.id === supplier.id)) {
    await changeSupply(supplier, true)
    return
  }
  selectSupplier(supplyRow.value, supplier.id)
  supplyOpen.value = false
}
async function changeSupply(supplier: Option, enabled: boolean) {
  if (linking.value || !supplyRow.value) return
  const row = supplyRow.value
  linking.value = true
  linkError.value = ''
  try {
    const result = await PurchaseOrderAPI.setSupply(goodsId(row), supplier.id, enabled)
    if (result.code !== 10000) throw new Error(result.message || '供货关系保存失败')
    supplier.enabled = enabled ? 1 : 0
    await loadSupply(row)
    if (supplyError[goodsId(row)]) throw new Error('关系已保存，请关闭后重新加载供货商')
    if (enabled) {
      if (!activeSupply(row).some((s) => s.id === supplier.id))
        throw new Error('供货关系已变化，请重新选择')
      selectSupplier(row, supplier.id)
      supplyOpen.value = false
      error.value = ''
    }
  } catch (e) {
    linkError.value = e instanceof Error ? e.message : '供货关系保存失败'
  } finally {
    linking.value = false
  }
}
async function save() {
  if (saving.value) return
  error.value = ''
  try {
    if (!rows.value.length) throw new Error('请先添加商品')
    if (!header.documentNumber.trim() || header.documentNumber.trim().length > 28)
      throw new Error('本次采购编号应为1到28个字符')
    if (!header.documentDate || !header.arrivalDate || header.arrivalDate < header.documentDate)
      throw new Error('请填写日期，到货日期不能早于单据日期')
    rows.value.forEach((row, index) => {
      if (!validSupplier(row)) throw new Error(`第${index + 1}行请选择该商品的有效供货商`)
      if (!row.warehouseId) throw new Error(`第${index + 1}行请选择仓库`)
      if (
        row.price == null ||
        row.quantity == null ||
        !Number.isFinite(Number(row.price)) ||
        !Number.isFinite(Number(row.quantity)) ||
        Number(row.price) < 0 ||
        Number(row.quantity) <= 0
      )
        throw new Error(`第${index + 1}行单价和数量无效`)
    })
    saving.value = true
    const preview = new Map(groups.value.map((group) => [group.id, group]))
    const result = await PurchaseOrderAPI.split({
      number: header.documentNumber.trim(),
      time: header.documentDate,
      arrival: header.arrivalDate,
      data: header.remarks,
      rows: rows.value.map((row) => {
        const amount = amounts(row)
        return {
          supplier: row.supplierId,
          goods: goodsId(row),
          warehouse: row.warehouseId,
          unit: row.unit,
          attr: row.attr || '',
          price: Number(row.price),
          nums: Number(row.quantity),
          discount: Number(row.discount || 0),
          tax: Number(row.taxRate || 0),
          dsc: amount.discount,
          total: amount.net,
          tat: amount.tax,
          tpt: amount.total,
          data: row.remark || ''
        }
      })
    })
    if (result.code !== 10000 || !Array.isArray(result.data) || !result.data.length)
      throw new Error(result.message || '整批保存失败，输入已保留')
    saved.value = result.data.map((order) => ({
      ...order,
      supplierName: preview.get(order.supplier)?.name || order.supplier,
      total: preview.get(order.supplier)?.total ?? 0,
      submitted: false
    }))
    rows.value = []
    header.documentNumber = newNumber()
    header.remarks = ''
    persist()
    await nextTick()
    savedPanel.value?.scrollIntoView?.({ block: 'nearest' })
  } catch (e) {
    error.value = e instanceof Error ? e.message : '保存失败，输入已保留'
  } finally {
    saving.value = false
  }
}
function refreshOptions() {
  void loadWarehouses()
  new Map(rows.value.map((row) => [goodsId(row), row])).forEach((row) => void loadSupply(row))
}
onMounted(refreshOptions)
usePageRevisit(() => {
  // A reviewer may already have processed this batch in the order list.
  saved.value = []
  refreshOptions()
})
</script>
<style scoped>
.purchase-entry {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 18px;
  min-width: 0;
  container-type: inline-size;
  color: var(--el-text-color-regular);
  font-size: 14px;
}
.panel {
  padding: 18px 20px;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  min-width: 0;
  scroll-margin-top: 14px;
}
.entry-header {
  display: grid;
  grid-template-columns: 1.25fr 1fr 1fr;
  max-width: 950px;
  gap: 20px;
}
.entry-header :deep(.el-form-item) {
  margin: 0;
  min-width: 0;
}
.entry-header :deep(.el-date-editor) {
  width: 100%;
  min-width: 0;
}
.bar,
.saved-row,
.supplier-tools {
  display: flex;
  align-items: center;
  gap: 10px;
}
.bar,
.saved-row {
  flex-wrap: wrap;
}
.bar .el-button {
  margin: 0;
}
h3 {
  margin: 0 auto 0 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}
small {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  font-weight: 400;
}
h3 small {
  margin-left: 6px;
}
.goods-title {
  margin: 20px 0 12px;
  padding-top: 16px;
  border-top: 1px solid var(--el-border-color-lighter);
}
.line-grid {
  display: grid;
  grid-template-columns: 1.45fr 2fr 1.3fr 1fr 0.94fr 0.75fr 1fr 1fr 46px;
  align-items: center;
  gap: 12px;
  padding: 12px;
  text-align: center;
  font-variant-numeric: tabular-nums;
}
.headings {
  background: var(--el-fill-color-light);
  border-radius: 6px;
  font-size: 13px;
}
.line-grid > * {
  min-width: 0;
  overflow-wrap: anywhere;
}
.line-grid > :nth-child(-n + 3) {
  text-align: left;
}
.line,
.saved-row,
.empty {
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.line small,
.saved-row small {
  display: block;
  margin-top: 4px;
}
.line strong,
.saved-row strong {
  color: var(--el-text-color-primary);
  font-weight: 500;
}
.supplier-tools .el-select {
  flex: 1;
  min-width: 0;
}
.el-input-number,
.warehouse :deep(.el-select-v2) {
  width: 100%;
}
.el-pagination {
  margin-top: 12px;
  justify-content: flex-end;
}
.line :deep(.el-input-number .el-input__wrapper) {
  padding: 0 5px;
}
.field-label {
  display: none;
}
.empty {
  text-align: center;
  padding: 36px 10px;
  color: var(--el-text-color-secondary);
}
.notes {
  margin-top: 16px;
}
.error,
.warning {
  margin-top: 12px;
  line-height: 1.6;
  font-size: 13px;
}
.error {
  color: var(--el-color-danger);
}
.warning {
  color: var(--el-color-warning-dark-2);
}
.split-preview p,
.saved-row {
  margin: 12px 0 0;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
.saved-row {
  padding: 0 0 12px;
  gap: 16px;
}
.saved-row:last-child {
  border: 0;
  padding-bottom: 0;
}
.saved-row > div {
  margin-right: auto;
}
@container (max-width: 1170px) {
  .entry-header {
    gap: 10px;
  }
  .headings {
    display: none;
  }
  .line {
    grid-template-columns: repeat(10, minmax(0, 1fr));
    text-align: left;
    padding: 16px 0;
    border-top: 1px solid var(--el-border-color-lighter);
    border-bottom: 0;
  }
  .line > div {
    grid-column: span 2;
  }
  .line > .product {
    grid-column: span 3;
  }
  .line > .supplier {
    grid-column: span 4;
  }
  .line > .warehouse {
    grid-column: span 2;
  }
  .line > .el-button {
    grid-area: 1/10;
    align-self: end;
    height: 32px;
  }
  .field-label {
    display: block;
    font-size: 12px;
    margin-bottom: 5px;
    color: var(--el-text-color-secondary);
  }
  .amount {
    line-height: 32px;
  }
  .amount .field-label {
    line-height: normal;
  }
}
@container (max-width: 820px) {
  .entry-header {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .entry-header :deep(.el-form-item:first-child) {
    grid-column: 1/-1;
  }
  .line {
    grid-template-columns: repeat(6, minmax(0, 1fr));
  }
  .line > .product {
    grid-column: span 5;
  }
  .line > .el-button {
    grid-area: 1/6;
  }
  .line > .amount {
    grid-column: span 3;
  }
}
@container (max-width: 520px) {
  .panel {
    padding: 14px;
  }
  .entry-header {
    grid-template-columns: 1fr;
  }
  .line > .supplier,
  .line > .warehouse,
  .line > .amount {
    grid-column: 1/-1;
  }
  .bar h3 {
    flex-basis: 100%;
  }
}
</style>
