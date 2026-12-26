<template>
  <section class="purchase-entry" aria-label="统一采购">
    <section v-if="saved.length" ref="savedPanel" class="panel" aria-label="已生成采购订单">
      <PurchaseBatchResult :batch-number="savedNumber" :orders="saved" @new-order="startNext" />
    </section>
    <section v-else class="panel">
      <div class="bar order-heading">
        <h3>采购计划</h3>
        <el-button :disabled="saving" @click="router.push('/purchase-booking-report')"
          >查询采购订单</el-button
        >
      </div>
      <p class="flow-help">同一家供货商的商品合单审核。下单时填预计到货日期，分批到货时按每次实际收货日期和数量开采购单，审核后入库。</p>
      <el-form class="entry-header" label-position="top" :disabled="saving">
        <el-form-item :label="groups.length > 1 ? '本次采购主编号' : '采购订单编号'">
          <el-input readonly :title="header.documentNumber" :model-value="header.documentNumber" maxlength="28" placeholder="自动生成" />
        </el-form-item>
        <el-form-item label="单据日期">
          <el-date-picker
            v-model="header.documentDate"
            value-format="YYYY-MM-DD"
            type="date"
            placeholder="单据日期"
          />
        </el-form-item>
        <el-form-item label="预计到货日期">
          <el-date-picker
            v-model="header.arrivalDate"
            value-format="YYYY-MM-DD"
            type="date"
            placeholder="请选择预计到货日期"
          />
        </el-form-item>
        <el-form-item class="bulk-warehouse" label="统一入库仓库">
          <el-select-v2
            :model-value="defaultWarehouse?.id"
            :options="warehouseOptions"
            filterable
            :disabled="saving || !!warehouseError"
            aria-label="统一入库仓库"
            placeholder="选一次，整单沿用"
            @change="(id: string) => applyWarehouse(id)"
          >
            <template #label="{ value }">{{ warehouseNames.get(value) || '请重新选仓' }}</template>
          </el-select-v2>
        </el-form-item>
      </el-form>
      <div v-if="warehouseError" class="error" role="alert">
        {{ warehouseError }} <el-button link @click="loadWarehouses">重新加载仓库</el-button>
      </div>
      <div v-else class="warehouse-hint">
        <template v-if="defaultWarehouse && separateCount">
          {{ separateCount }} 行已单独选仓，更换统一仓库时保留。
          <el-button link type="primary" :disabled="saving" @click="selectDefault(defaultWarehouse, true)">全部改用此仓</el-button>
        </template>
        <template v-else-if="defaultWarehouse">新增商品沿用此仓，个别商品可在明细中改仓。</template>
        <template v-else-if="rows.some(row => row.warehouseId)">当前按行选仓，选择统一仓库会替换全部行。</template>
        <template v-else>首次选仓会带入整单，个别商品可在明细中改仓。</template>
      </div>
      <div class="bar goods-title">
        <h3>
          采购明细
          <small v-if="rows.length">{{ distinctGoods.length }} 种商品 · {{ rows.length }} 行</small>
        </h3>
        <el-button
          v-if="rows.length"
          type="primary"
          :icon="Plus"
          :disabled="saving"
          @click="productsOpen = true"
          >添加商品</el-button
        >
      </div>
      <div v-if="rows.length" class="bulk-settings">
        <div class="bulk-title">
          <strong>统一采购</strong>
          <small>应用到全部 {{ rows.length }} 行，个别商品可在下方调整</small>
        </div>
        <label class="bulk-supplier">
          <span>统一供货商</span>
          <el-select-v2
            :model-value="commonSupplier"
            :options="supplierOptions"
            :disabled="saving || !!catalogError || !supplierOptions.length"
            :loading="loadingSupply"
            aria-label="统一供货商"
            filterable
            :placeholder="supplierHint"
            @change="applySupplier"
            style="width: 100%"
          >
            <template #default="{ item }">
              <span>{{ item.name }} {{ item.number }}</span>
              <span class="coverage">{{
                item.missing ? '需确认 ' + item.missing + ' 种' : '可供应全部'
              }}</span>
            </template>
          </el-select-v2>
        </label>
      </div>
      <div v-if="catalogError" class="error" role="alert">
        {{ catalogError }}
        <el-button link type="primary" @click="loadSupply()">重新加载供货商</el-button>
      </div>
      <div v-else-if="rows.length && !loadingSupply && !supplierOptions.length" class="warning">
        没有能供应全部商品的供货商。请在下方分别选择，或请资料管理员补充供货关系。
      </div>
      <div v-else-if="rows.length && !loadingSupply" class="flow-help">
        本次可选 {{ supplierOptions.length }} 家，其中 {{ coveredCount }} 家已关联全部商品。
        仅显示当前组织可用的供货商。{{ canManage ? '选择标有“需确认”的供货商前，请确认对方能供货。' : '缺少供货商时，请联系管理员检查所属组织和商品供货关系。' }}
      </div>
      <div v-if="rows.length" class="line-grid headings" aria-hidden="true">
        <span>商品 / 单位</span><span>本行供应商</span><span>入库仓库</span> <span>单价</span
        ><span>数量</span><span>税率 %</span><span>未税金额</span><span>价税合计</span
        ><span>操作</span>
      </div>
      <OrderItemsEmpty v-if="!rows.length" purchase :disabled="saving" @add="productsOpen = true" />
      <div v-for="(row, index) in rows" :key="index" class="line-grid line">
        <div class="product">
          <strong>{{ index + 1 }}. {{ row.productName }}</strong>
          <small>{{ row.productCode }} · {{ row.unit }}</small>
        </div>
        <div class="supplier">
          <span class="field-label">本行供应商</span>
          <div class="supplier-tools">
            <span v-if="catalogError">请重新加载</span>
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
              <el-button
                v-if="canManage"
                link
                type="primary"
                :disabled="saving"
                @click="openSupply(row)"
                >更多供货商</el-button
              >
            </template>
            <span v-else-if="!canManage" class="error">请联系管理员关联供货商</span>
            <el-button v-else type="primary" plain :disabled="saving" @click="openSupply(row)"
              >＋ 选择或关联供货商</el-button
            >
          </div>
        </div>
        <div class="warehouse" :class="{ separate: isSeparate(row) }">
          <span class="field-label">入库仓库</span>
          <el-select-v2
            :model-value="row.warehouseId"
            @change="(id: string) => applyWarehouse(id, row)"
            :options="warehouseOptions"
            placeholder="选择仓库"
            filterable
            :disabled="saving"
            aria-label="入库仓库"
          >
            <template #label="{ value }">{{ warehouseNames.get(value) || '请重新选仓' }}</template>
          </el-select-v2>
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
      <el-input
        v-model="header.remarks"
        class="notes"
        maxlength="256"
        placeholder="采购备注（可选）"
        :disabled="saving"
      />
    </section>
    <section
      v-if="rows.length && groups.length && !missingSuppliers"
      class="panel split-preview"
      aria-label="订单预览"
    >
      <h3>
        {{
          groups.length === 1
            ? '合并为 1 张采购订单'
            : '按 ' + groups.length + ' 家供货商生成 ' + groups.length + ' 张订单'
        }}
      </h3>
      <p v-if="groups.length > 1">共用上方主编号，按供货商加尾号，方便分别收货和对账。可以一次送审、批量审核。</p>
      <p v-if="!missingWarehouses">计划入库 · {{ warehouseSummary }}</p>
      <p v-for="(group, index) in groups" :key="group.id">
        {{ orderNumber(index) }} · {{ group.name }} ·
        {{ group.rows.length }} 行 · 含税 {{ group.total.toFixed(4) }} 元
      </p>
    </section>
    <footer v-if="rows.length" class="panel checkout">
      <div class="checkout-info" aria-live="polite">
        <strong>{{ distinctGoods.length }} 种商品 · 含税合计 {{ batchTotal.toFixed(4) }} 元</strong>
        <div v-if="error" class="error" role="alert">{{ error }}</div>
        <div v-else class="next-action">{{ nextAction }}</div>
      </div>
      <div class="bar">
        <el-button
          :disabled="!ready || saving"
          :loading="saving && !submitting && !linking"
          @click="save(false)"
          >保存草稿</el-button
        >
        <el-button
          :disabled="!ready || saving"
          :loading="saving && submitting"
          type="primary"
          @click="save(true)"
          >保存并提交审批</el-button
        >
      </div>
    </footer>
    <OperationPopTable v-if="productsOpen" @confirm="addProducts" @close="productsOpen = false" />
    <SupplyLinks
      v-if="supplyRow"
      :subject="{
        id: goodsId(supplyRow),
        name: supplyRow.productName,
        number: supplyRow.productCode
      }"
      pick
      @select="choose"
      @changed="loadSupply()"
      @close="supplyRow = null"
      @manage="goManage"
    />
  </section>
</template>
<script setup lang="ts">
import { generateBillNumber } from '@/utils/billNumber'
import OrderItemsEmpty from '@/components/workspace/OrderItemsEmpty.vue'
import { Plus } from '@element-plus/icons-vue'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { ElMessage, ElMessageBox } from 'element-plus'
import { receivingAmounts } from '@/utils/receivingAmounts'
import { h, computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { usePurchaseStore } from '@/stores/purchase'
import { CommonAPI } from '@/apis/common/api'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'
import { purchaseSelectionRows } from '@/utils/purchaseEntry'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import { takeOrder } from '@/views/sales/orderCopy'
import PurchaseBatchResult from './PurchaseBatchResult.vue'
import { useOrderWarehouse } from './useOrderWarehouse'
import type { BatchOrder } from '@/utils/purchaseEntry'
import SupplyLinks from '@/views/basicdata/SupplyLinks.vue'
type Row = Record<string, any>
type Candidate = { id: string; name: string; number: string }
type Supplier = Candidate & { enabled: number }
const router = useRouter(),
  store = usePurchaseStore()
const today = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const newNumber = () => generateBillNumber('CGDD')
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
const { defaultWarehouse, separateCount, isSeparate, restoreWarehouse, selectDefault, selectLine } =
  useOrderWarehouse(() => rows.value)
restoreWarehouse(cached?.headerForm.defaultWarehouseId)
const savedPanel = ref<HTMLElement>()
const productsOpen = ref(false),
  writing = ref(false),
  linking = ref(false),
  submitting = ref(false),
  saving = computed(() => writing.value || linking.value),
  error = ref(''),
  warehouseError = ref('')
const warehouses = ref<Array<{ id: string; name: string }>>([])
// A line's filtered dropdown can still be closing when the order changes its warehouse.
const warehouseNames = computed(() => new Map(warehouses.value.map(w => [w.id, w.name])))
const warehouseOptions = computed(() =>
  warehouses.value.map((w) => ({ value: w.id, label: w.name }))
)
const catalog = ref<Record<string, Supplier[]>>({})
const catalogError = ref('')
const loadingSupply = ref(false)
const candidates = ref<Candidate[]>([])
const canManage = ref(false)
const supplyRow = ref<Row | null>(null)
const saved = ref<BatchOrder[]>([])
const savedNumber = ref('')
function orderNumber(index: number) {
  return header.documentNumber + (groups.value.length > 1 ? '-' + String(index + 1).padStart(3, '0') : '')
}
function startNext() {
  saved.value = []
  savedNumber.value = ''
  Object.assign(header, { documentNumber: newNumber(), documentDate: today(), arrivalDate: today(), remarks: '' })
  persist()
}
const goodsId = (row: Row) => String(row.goodsId || row.key || '')
const round = (value: number) => Number(value.toFixed(4))
function amounts(row: Row) {
  const price = Number(row.price || 0),
    qty = Number(row.quantity || 0)
  const { net, actual } = receivingAmounts(
    price,
    qty,
    Number(row.discount || 0),
    Number(row.taxRate || 0)
  )
  return { net, total: actual, tax: round(actual - net) }
}
const activeSupply = (row: Row) =>
  (catalog.value[goodsId(row)] || []).filter((s) => Number(s.enabled) === 1)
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
const distinctGoods = computed(() => [...new Set(rows.value.map(goodsId))])
const missingWarehouses = computed(() => rows.value.filter(row => !warehouseNames.value.has(row.warehouseId)).length)
const commonSupplier = computed(() => {
  const first = rows.value[0]?.supplierId
  return first && rows.value.every((row) => row.supplierId === first && validSupplier(row))
    ? first
    : undefined
})
const warehouseSummary = computed(() => {
  const counts = new Map<string, number>()
  for (const row of rows.value) {
    counts.set(row.warehouseId, (counts.get(row.warehouseId) || 0) + 1)
  }
  return warehouses.value.filter(w => counts.has(w.id))
    .map(w => w.name + ' ' + counts.get(w.id) + ' 行').join('、')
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
const batchTotal = computed(() =>
  rows.value.reduce((sum, row) => round(sum + amounts(row).total), 0)
)
const ready = computed(
  () =>
    rows.value.length > 0 &&
    !loadingSupply.value &&
    !catalogError.value &&
    !warehouseError.value &&
    !missingSuppliers.value &&
    !missingWarehouses.value
)
const nextAction = computed(() => {
  if (loadingSupply.value) return '正在核对供货关系…'
  if (catalogError.value || warehouseError.value) return '请先重新加载供货商或仓库。'
  if (missingSuppliers.value)
    return '还有 ' + missingSuppliers.value + ' 行未选供货商，请在上方统一选择或按行选择。'
  if (missingWarehouses.value)
    return '还有 ' + missingWarehouses.value + ' 行未选仓库，请选择统一入库仓库或按行选择。'
  return '将生成 ' + groups.value.length + ' 张订单。核对数量和金额后，点击“保存并提交审批”。'
})
function persist() {
  store.savePurchaseBookData({
    headerForm: { ...header, defaultWarehouseId: defaultWarehouse.value?.id, supplier: '', supplierId: '' },
    tableData: rows.value.map((row) => ({ ...row })),
    isAudited: false
  })
}
watch(
  [header, rows, defaultWarehouse],
  () => {
    error.value = ''
    persist()
  },
  { deep: true }
)
async function loadWarehouses() {
  try {
    warehouseError.value = ''
    warehouses.value = (await CommonAPI.getWarehouseNameList('booking')).filter(w => w.id && w.name)
    if (!warehouses.value.length) {
      warehouseError.value = '暂无可用仓库，请先在仓库管理中添加仓库。'
      return
    }
    if (defaultWarehouse.value)
      defaultWarehouse.value = warehouses.value.find(w => w.id === defaultWarehouse.value?.id)
    for (const row of rows.value) {
      if (row.warehouseId && !warehouseNames.value.has(row.warehouseId)) {
        row.warehouseId = null
        row.warehouse = ''
      }
    }
  } catch (e) {
    warehouseError.value = e instanceof Error ? e.message : '仓库加载失败'
  }
}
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
function addProducts(products: Row[]) {
  const start = rows.value.length
  if (start + products.length > 200) {
    ElMessage.warning('每次最多采购 200 行商品，请减少选择数量')
    return
  }
  const preferred = commonSupplier.value
  rows.value.push(...purchaseSelectionRows(products, {
    warehouseId: defaultWarehouse.value?.id,
    warehouse: defaultWarehouse.value?.name
  }))
  productsOpen.value = false
  void loadSupply(rows.value.slice(start), preferred)
}
function applyWarehouse(id: string, row?: Row) {
  const warehouse = warehouses.value.find(w => w.id === id)
  if (saving.value || !warehouse) return
  if (row) selectLine(row, warehouse)
  else selectDefault(warehouse)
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
function goManage() {
  persist()
  supplyRow.value = null
  void router.push('/supplier-manage')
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
async function save(submit: boolean) {
  if (saving.value) return
  error.value = ''
  try {
    if (!rows.value.length) throw new Error('请先添加商品')
    if (!header.documentNumber.trim() || header.documentNumber.trim().length > 28)
      throw new Error('采购编号异常，请重新开单')
    if (!header.documentDate) throw new Error('请选择单据日期')
    if (!header.arrivalDate) throw new Error('请选择预计到货日期')
    if (header.arrivalDate < header.documentDate) throw new Error('预计到货日期不能早于单据日期')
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
    writing.value = true
    submitting.value = submit
    if (submit) {
      const details = groups.value.map((group, index) =>
        h('li', orderNumber(index) + ' · ' + group.name + ' · ' + group.rows.length + ' 行 · ' + group.total.toFixed(4) + ' 元')
      )
      await ElMessageBox.confirm(
        h('div', [
          h(
            'p',
            '共 ' +
              distinctGoods.value.length +
              ' 种商品，生成 ' +
              groups.value.length +
              ' 张采购订单，含税 ' +
              batchTotal.value.toFixed(4) +
              ' 元。'
          ),
          h(
            'ul',
            { style: 'max-height:180px;overflow:auto;padding-left:20px;line-height:1.8' },
            details
          ),
          h('p', '计划入库 · ' + warehouseSummary.value),
          h('p', '提交后进入待审核列表，不会入库或付款。审核前可按订单撤回。')
        ]),
        '确认提交审批',
        { confirmButtonText: '确认提交', cancelButtonText: '返回核对' }
      )
    }
    const preview = new Map(groups.value.map((group) => [group.id, group]))
    const result = await PurchaseOrderAPI.split({
      submit,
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
          total: amount.net,
          tat: amount.tax,
          tpt: amount.total,
          data: row.remark || ''
        }
      })
    })
    if (result.code !== 10000 || !Array.isArray(result.data) || !result.data.length)
      throw new Error(result.message || '整批保存失败，输入已保留')
    savedNumber.value = header.documentNumber
    saved.value = result.data.map((order) => ({
      ...order,
      supplierName: preview.get(order.supplier)?.name || order.supplier,
      total: preview.get(order.supplier)?.total ?? 0,
      lines: (preview.get(order.supplier)?.rows || []).map(row => ({
        product: row.productName,
        quantity: Number(row.quantity),
        unit: row.unit,
        warehouse: warehouseNames.value.get(row.warehouseId) || '',
        amount: amounts(row).total
      })),
      submitted: order.submitted === true
    }))
    rows.value = []
    defaultWarehouse.value = undefined
    header.documentNumber = ''
    header.remarks = ''
    persist()
    await nextTick()
    savedPanel.value?.scrollIntoView?.({ block: 'nearest' })
  } catch (e) {
    if (e === 'cancel' || e === 'close') return
    error.value = e instanceof Error ? e.message : '保存失败，输入已保留'
  } finally {
    writing.value = false
    submitting.value = false
  }
}
function copySaleProducts() {
  const source = takeOrder('purchase', rows.value.length > 0 || !!header.remarks || saving.value)
  if (!source) return
  if (saved.value.length) startNext()
  header.remarks = '参考销售订单 ' + source.number
  addProducts(
    source.items.map((item) => ({
      id: item.goods,
      code: item.number,
      name: item.name,
      unit: item.unit,
      attr: item.attr,
      quantity: item.nums,
      purchasePrice: item.buy ?? 0
    }))
  )
}
function refreshOptions() {
  void loadWarehouses()
  void loadSupply()
}
onMounted(() => {
  refreshOptions()
  copySaleProducts()
})
usePageRevisit(() => {
  refreshOptions()
  copySaleProducts()
})
</script>
<style scoped>
.purchase-entry {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 0;
  min-width: 0;
  container-type: inline-size;
  color: var(--el-text-color-regular);
  font-size: 14px;
}
.panel {
  padding: 22px 24px;
  box-shadow: var(--psi-shadow);
  background: var(--el-bg-color);
  border: 1px solid var(--psi-border);
  border-radius: 14px;
  min-width: 0;
  scroll-margin-top: 14px;
}
.order-heading {
  margin-bottom: 18px;
}
.entry-header :deep(.el-form-item__label) {
  line-height: 20px;
  margin: 0 0 6px;
  font-size: 13px;
}
.entry-header :deep(.el-input__wrapper),
.bulk-warehouse :deep(.el-select__wrapper),
.notes :deep(.el-input__wrapper) {
  min-height: 38px;
}
.entry-header {
  display: grid;
  grid-template-columns: minmax(286px, 1.35fr) repeat(2, minmax(155px, 0.8fr)) minmax(210px, 1fr);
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
.supplier-tools {
  display: flex;
  align-items: center;
  gap: 10px;
}
.bar {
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
.line {
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.line small {
  display: block;
  margin-top: 4px;
}
.line strong {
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
.split-preview p {
  margin: 12px 0 0;
  line-height: 1.6;
  overflow-wrap: anywhere;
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
@container (max-width: 950px) {
  .entry-header {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@container (max-width: 820px) {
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
  .bar:not(.order-heading) h3 {
    flex-basis: 100%;
  }
}

.warehouse-hint {
  text-align: right;
  margin-top: 8px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}
.warehouse.separate :deep(.el-select__wrapper) {
  background: var(--el-color-primary-light-9);
}
.bulk-settings {
  display: grid;
  grid-template-columns: minmax(240px, 1fr) minmax(230px, 2fr);
  align-items: center;
  gap: 18px;
  padding: 14px 16px;
  margin: 0 0 14px;
  border-radius: 8px;
  border: 1px solid var(--el-color-primary-light-8);
  background: var(--el-color-primary-light-9);
}
.bulk-title strong {
  color: var(--el-color-primary);
  font-size: 16px;
}
.bulk-title small {
  display: block;
  margin-top: 5px;
  color: var(--el-text-color-regular);
}
.bulk-settings label {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.bulk-settings label > span {
  font-weight: 500;
  font-size: 13px;
}
.coverage {
  margin-left: 12px;
  color: var(--el-text-color-secondary);
  font-size: 12px;
}
.checkout {
  position: sticky;
  bottom: 0;
  z-index: 4;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 20px;
  box-shadow: 0 -3px 14px rgba(26, 48, 82, 0.06);
}
.checkout-info strong {
  font-size: 16px;
  color: var(--el-text-color-primary);
}
.next-action,
.checkout-info .error {
  font-size: 13px;
  line-height: 1.55;
  margin: 4px 0 0;
}
.flow-help {
  margin: -6px 0 16px;
  font-size: 13px;
  line-height: 1.6;
}
@container (max-width:810px) {
  .bulk-settings {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .bulk-title {
    grid-column: 1/-1;
  }
  .bulk-title small {
    display: inline;
    margin-left: 10px;
  }
}
@container (max-width:530px) {
  .checkout {
    padding: 12px;
  }
  .checkout .bar {
    width: 100%;
  }
  .checkout .el-button {
    flex: 1;
    padding: 8px 6px;
  }
}
</style>
