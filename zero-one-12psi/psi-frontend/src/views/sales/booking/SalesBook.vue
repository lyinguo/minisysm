<template>
  <section ref="entry" class="sales-entry page-container" aria-label="销售订单录入">
    <div class="panel">
      <div ref="orderHeader" class="section-title">
        <h3>订单信息</h3>
        <el-tag v-if="id || loading || loadError" :type="approved ? 'success' : dirty || !id ? 'info' : 'warning'">{{
          status
        }}</el-tag>
        <div class="tools">
          <el-button link type="primary" :disabled="busy" @click="openOrderList"
            >销售订单列表</el-button
          >
          <el-button v-if="id || loadError || hasInput" link type="primary" :disabled="busy" @click="newOrder">新建订单</el-button>
        </div>
      </div>
      <el-alert v-if="loadError" type="error" :closable="false" :title="loadError">
        <el-button link @click="reload()">重试</el-button>
      </el-alert>
      <el-alert
        v-else-if="choiceError && !approved"
        type="error"
        :closable="false"
        :title="choiceError"
      >
        <el-button link @click="loadChoices()">重新加载客户和仓库</el-button>
      </el-alert>
      <div class="header-form">
        <SalesField tag="label" :message="attempted ? headerIssues.customer : undefined"
          ><span>客户 <small v-if="!locked && !customer">必选</small></span>
          <el-input
            class="customer-select"
            :model-value="customerName"
            placeholder="请选择客户"
            readonly
            :disabled="locked"
            @click="showCustomers = true"
            @keydown.enter="showCustomers = true"
            :suffix-icon="ArrowDown"
          />
        </SalesField>
        <SalesField tag="label" :message="attempted ? headerIssues.date : undefined"
          >单据日期
          <el-date-picker
            v-model="date"
            :automatic-dropdown="!attempted || !headerIssues.date"
            :disabled="locked"
            value-format="YYYY-MM-DD"
            placeholder="请选择日期"
            style="width: 100%"
          />
        </SalesField>
        <SalesField tag="label" :message="attempted ? headerIssues.number : undefined"
          >订单编号
          <el-input
            readonly :title="number" :model-value="number"
            maxlength="32"
            placeholder="自动生成"
          />
        </SalesField>
      </div>
      <OrderFulfillment
        v-if="approved && id && !loadError"
        :order-id="id"
        :disabled="busy"
        @reverse="verify(false)"
        @resume="reload"
      />
      <div class="section-title goods-tools">
        <h3>商品明细</h3>
        <span v-if="approved" class="hint"
          >{{ lines.length }} 行商品 · 含税合计 {{ money(actual) }} 元</span
        >
        <el-button v-if="approved && lines.length" link type="primary" :aria-expanded="showOrderLines" @click="showOrderLines = !showOrderLines">
          {{ showOrderLines ? '收起订单明细' : '查看订单明细' }}
        </el-button>
        <el-button
          v-if="!locked && lines.length" :disabled="lines.length >= 200"
          plain
          type="primary"
          :icon="Plus"
          @click="showProducts = true"
          >添加商品</el-button
        >
        <template v-if="lines.length && !approved">
          <el-button link type="primary" :loading="planning" @click="refreshPlan()">刷新库存</el-button>
          <el-button link type="primary" :aria-expanded="bulkOpen" @click="bulkOpen = !bulkOpen">
            {{ bulkOpen ? '收起批量设置' : '批量设置仓库和税率' }}
          </el-button>
        </template>
        <el-popover v-if="lines.length && (!approved || showOrderLines)" trigger="click" placement="bottom-end" width="200">
          <template #reference
            ><el-button link type="primary" class="view-options">更多列</el-button></template
          >
          <el-checkbox-group v-model="columns">
            <el-checkbox v-for="label in optionalColumns" :key="label" :value="label">{{
              label
            }}</el-checkbox>
          </el-checkbox-group>
        </el-popover>
      </div>
      <div v-if="lines.length && !approved && bulkOpen" class="bulk-tools">
        <label class="bulk"
          >统一发货仓
          <el-select-v2
            :model-value="commonWarehouse"
            filterable
            :options="warehouseOptions"
            clearable
            placeholder="自动配货"
            aria-label="统一出库仓库"
            :disabled="locked"
            :loading="choiceLoading"
            @change="applyWarehouse"
            style="width: 220px"
          />
        </label>
        <el-button :disabled="locked" @click="showTax = true">批量设税率</el-button>
      </div>
      <div v-if="planError && !approved" class="allocation-help error" role="alert">{{ planError }}，请刷新库存后核对。</div>
      <OrderItemsEmpty
        v-if="!lines.length"
        :loading="loading"
        :disabled="locked"
        @add="showProducts = true"
      />
      <div v-else v-show="!approved || showOrderLines" class="line-grid">
        <article v-for="(line, i) in lines" :key="line.key" class="sale-line">
          <SalesField :message="lineErrors[i]?.product" class="product">
            <strong>{{ i + 1 }}. {{ line.productName }}</strong>
            <small>{{
              [line.productCode, line.spec, line.attr, line.unit].filter(Boolean).join(' · ')
            }}</small>
          </SalesField>
          <SalesField tag="label" :message="lineErrors[i]?.warehouse" class="warehouse"
            >发货方式
            <span v-if="approved">{{ line.warehouse ? line.warehouseName || warehouseLabel(line.warehouse) : '按库存自动配货' }}</span>
            <el-select-v2
              v-else
              :model-value="line.warehouse || undefined"
              clearable
              @change="value => line.warehouse = value || ''"
              filterable
              :disabled="locked"
              :options="warehouseOptions"
              placeholder="自动配货"
              aria-label="销售仓库"
              :loading="choiceLoading"
            />
          </SalesField>
          <SalesField tag="label" :message="lineErrors[i]?.price"
            >单价（元）
            <el-input-number
              v-model="line.price"
              :readonly="locked"
              :min="0"
              :max="99999999.9999"
              :controls="false"
              aria-label="单价"
              @change="value => { if (value) line.price = Number(value.toFixed(4)) }"
            />
          </SalesField>
          <SalesField tag="label" :message="lineErrors[i]?.quantity"
            >订购数量
            <el-input-number
              v-model="line.quantity"
              :readonly="locked"
              :min="0"
              :max="99999999.9999"
              :controls="false"
              aria-label="订购数量"
              @change="value => { if (value) line.quantity = Number(value.toFixed(4)) }"
            />
          </SalesField>
          <SalesField tag="label" :message="lineErrors[i]?.taxRate" v-if="columns.includes('税率') || line.taxRate || lineErrors[i]?.taxRate" class="line-tax"
            >税率 %
            <el-input-number
              v-model="line.taxRate"
              :readonly="locked"
              :min="0"
              :max="100"
              :precision="2"
              :controls="false"
              aria-label="税率"
            />
          </SalesField>
          <div class="line-total">
            价税合计（元）<strong>{{ money(totals[i].total) }}</strong>
          </div>
          <el-button
            v-if="!approved"
            link
            type="danger"
            :disabled="locked"
            @click="lines.splice(i, 1)"
            >移除</el-button
          >
          <div v-if="!approved && planning" class="allocation">正在核对库存…</div>
          <div v-else-if="!approved && plans[i]" class="allocation" :class="{short: plans[i].warning || plans[i].shortage || plans[i].moves.length}">
            <strong v-if="!plans[i].warning && !plans[i].service">{{ line.warehouse ? '指定仓可发' : '可发库存' }} {{ availability(plans[i], line.unit) }}</strong>
            {{ describePlan(plans[i], line.unit) }}
            <span v-if="plans[i].shortage && plans[i].shortageReason === 'RESERVED'">。先查待出库销售单，避免重复备货。</span>
            <span v-else-if="plans[i].shortage && plans[i].shortageReason === 'OTHER_ORG'">。其他组织的货不能从本单发出，请确认开单组织。</span>
            <span v-else-if="plans[i].shortage && plans[i].shortageReason === 'MISSING_WAREHOUSE'">。请仓管核实库存对应的仓库后再发货。</span>
          </div>
          <div
            class="line-extras"
            v-if="columns.some((c) => !approved || c !== '行备注') || line.discount || lineErrors[i]?.discount || line.remark"
          >
            <span v-if="columns.includes('未税金额')">未税 {{ money(totals[i].amount) }}</span>
            <span v-if="columns.includes('税额')">税额 {{ money(totals[i].taxAmount) }}</span>
            <SalesField tag="label" :message="lineErrors[i]?.discount" v-if="columns.includes('折扣率') || line.discount || lineErrors[i]?.discount"
              >折扣率 %
              <el-input-number
                v-model="line.discount"
                :min="0"
                :max="100"
                :precision="2"
                :controls="false"
                :readonly="locked"
                aria-label="折扣率"
              />
            </SalesField>
            <el-input
              v-if="(!approved && columns.includes('行备注')) || line.remark"
              v-model="line.remark"
              :disabled="locked"
              maxlength="256"
              placeholder="行备注（可选）"
            />
          </div>
        </article>
      </div>
    </div>
    <details ref="extras" v-show="lines.length" class="panel order-details"
      :class="{ 'field-error': attempted && footerIssue }" :open="!!footerIssue">
      <summary>交货日期、物流与备注<span>{{ footer.arrival.slice(0, 10) }}</span></summary>
      <div v-if="attempted && footerIssue" class="error" role="alert">{{ footerIssue }}</div>
      <DocumentForm
        ref="documentFormRef"
        :key="footerKey"
        :fields="fields"
        :amount="net"
        :amount-precision="4"
        :computed-amounts="true"
        :disabled="locked"
        :optional-fields="[
          'arrivalDate',
          'relatedPerson',
          'logistics',
          'documentAttachment',
          'remarks'
        ]"
      />
    </details>
    <footer class="panel next" v-if="(!approved && lines.length) || error">
      <div role="status" aria-live="polite">
        <strong>{{ lines.length }} 行商品 · 含税合计 {{ money(actual) }} 元</strong>
        <div class="hint" :class="{ error: !!error }">
          <span v-if="!error && !busy" class="step-label">下一步</span>{{ error || hint }}
        </div>
      </div>
      <el-button
        v-if="!approved && (!id || dirty)"
        type="primary"
        :disabled="locked || choiceLoading || !!choiceError"
        :loading="saving"
        @click="save"
      >
        {{ id ? '保存修改' : '保存订单' }}
      </el-button>
      <el-button
        v-else-if="!approved"
        type="primary"
        :loading="auditing"
        :disabled="busy || !!loadError"
        @click="verify(true)"
        >审核订单</el-button
      >
    </footer>
    <el-dialog
      v-model="showCustomers"
      title="选择客户"
      width="min(720px,96vw)"
      append-to-body
      destroy-on-close
    >
      <SalesCustomerPicker
        :options="customers"
        :loading="choiceLoading"
        :error="choiceError"
        @search="selectCustomer"
      />
    </el-dialog>
    <OperationPopTable v-if="showProducts" sales booking :warehouse="commonWarehouse" :existing="lines"
      @confirm="addProducts" @close="showProducts = false" />
    <el-dialog v-model="showTax" title="批量设置税率" width="min(360px,96vw)">
      <el-input-number v-model="tax" :min="0" :max="100" :precision="2" aria-label="全部商品税率" />
      %
      <template #footer>
        <el-button @click="showTax = false">取消</el-button>
        <el-button type="primary" :disabled="locked || tax == null" @click="applyTax"
          >应用到全部商品</el-button
        >
      </template>
    </el-dialog>
  </section>
</template>

<script setup lang="ts">
import { generateBillNumber } from '@/utils/billNumber'
import { computed, nextTick, ref, watch, onMounted, onDeactivated } from 'vue'
import { useEntryDraft } from '@/composables/useEntryDraft'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { useRouter, useRoute, onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import { ArrowDown, Plus } from '@element-plus/icons-vue'
import OrderItemsEmpty from '@/components/workspace/OrderItemsEmpty.vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import DocumentForm from '@/components/documentform/DocumentForm.vue'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import SalesCustomerPicker from '../SalesCustomerPicker.vue'
import OrderFulfillment from './OrderFulfillment.vue'
import SalesField from './SalesField.vue'
import { checkLine, focusSalesError } from './salesFields'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { availability, useStockPlan, describePlan } from './stockPlan'
import { orderAmounts, orderFooter, restoreOrderFooter, reviewedLines, orderProduct, type Product } from './orderEditor'
import { useSalesChoices, orderItems, type Choice } from '../salesChoices'
import salesBookApi from '@/apis/sales/booking/salesBookApi'

type Line = {
  key: number
  goodsId: string
  productName: string
  productCode: string
  spec: string
  attr: string
  unit: string
  warehouse: string
  warehouseName?: string
  price: number
  quantity: number
  taxRate: number
  discount: number
  remark: string
}
const openDocument = useDocumentNavigation()
const router = useRouter(),
  route = useRoute()
const {
  customers,
  warehouseOptions,
  frame,
  load: loadChoices,
  loading: choiceLoading,
  error: choiceError
} = useSalesChoices('order')
const fields = [
  'documentCost',
  'actualAmount',
  'relatedPerson',
  'arrivalDate',
  'logistics',
  'documentAttachment',
  'remarks'
]
const bulkOpen = ref(false)
const optionalColumns = ['税率', '折扣率', '未税金额', '税额', '行备注']
const columns = ref<string[]>([])
const documentFormRef = ref<InstanceType<typeof DocumentForm>>()
const orderHeader = ref<HTMLElement>()
const entry = ref<HTMLElement>()
const extras = ref<HTMLDetailsElement>()
const attempted = ref(false)
const footerKey = ref(0)
const today = () => {
  const d = new Date()
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, '0'),
    String(d.getDate()).padStart(2, '0')
  ].join('-')
}
const newNumber = () => generateBillNumber('XSDD')
const number = ref(newNumber()),
  date = ref(today())
const id = ref(''),
  version = ref(''),
  approved = ref(false)
const customer = ref(''),
  customerName = ref('')
const lines = ref<Line[]>([])
const showOrderLines = ref(false)
watch([id, approved], () => { showOrderLines.value = false })
let lineKey = 0
const showProducts = ref(false),
  showCustomers = ref(false),
  showTax = ref(false),
  tax = ref(0)
const saving = ref(false),
  auditing = ref(false),
  loading = ref(false)
const error = ref(''),
  loadError = ref(''),
  saved = ref('')
const money = new Intl.NumberFormat('zh-CN', {
  useGrouping: false, minimumFractionDigits: 2, maximumFractionDigits: 4
}).format
const busy = computed(() => loading.value || saving.value || auditing.value)
const locked = computed(() => busy.value || approved.value || !!loadError.value)
const totals = computed(() =>
  lines.value.map((l) =>
    orderAmounts(Number(l.price), Number(l.quantity), Number(l.discount), Number(l.taxRate))
  )
)
const sum = (field: 'total' | 'amount') =>
  totals.value.reduce((n, t) => n + Math.round(t[field] * 10000), 0) / 10000
const actual = computed(() => sum('total')),
  net = computed(() => sum('amount'))
watch([actual, documentFormRef], () => {
  if (documentFormRef.value) documentFormRef.value.formdata.actualAmount = actual.value
})
const footer = computed(() => orderFooter(documentFormRef.value?.formdata, date.value))
const snapshot = computed(() =>
  JSON.stringify([customer.value, number.value, date.value, lines.value, footer.value])
)
const dirty = computed(() => !!id.value && snapshot.value !== saved.value)
async function confirmLeaving() {
  if (!dirty.value || approved.value || loading.value) return true
  try {
    await ElMessageBox.confirm('这张销售订单还有未保存的修改，离开后将丢失。', '离开销售订单', {
      confirmButtonText: '放弃修改',
      cancelButtonText: '继续编辑'
    })
    return true
  } catch {
    return false
  }
}
onBeforeRouteLeave(confirmLeaving)
onBeforeRouteUpdate(confirmLeaving)
watch(snapshot, () => {
  error.value = ''
})
const status = computed(() =>
  loading.value
    ? '读取中'
    : loadError.value
      ? '读取失败'
      : approved.value
        ? '已审核'
        : !id.value
          ? '新订单'
          : dirty.value
            ? '修改未保存'
            : '已保存 · 待审核'
)
const { plans, loading: planning, error: planError, refresh: refreshPlan } = useStockPlan(lines, approved)
const commonWarehouse = computed(() => {
  const first = lines.value[0]?.warehouse
  return first && lines.value.every((l) => l.warehouse === first) ? first : undefined
})
const warehouseNames = computed(() => new Map(warehouseOptions.value.map(w => [w.value, w.label])))
const warehouseLabel = (id: string) => warehouseNames.value.get(id) || '仓库不可用'
const customerIds = computed(() => new Set(customers.value.map(c => c.id)))
const headerIssues = computed(() => ({
  customer: customerIds.value.has(customer.value) ? '' : '请选择可用的客户',
  date: date.value ? '' : '请选择单据日期',
  number: number.value.trim() ? '' : '订单编号未生成，请重新开单'
}))
const footerIssue = computed(() => {
  if (date.value && footer.value.arrival.slice(0, 10) < date.value) return '交货日期不能早于订单日期。'
  return footer.value.pending ? '附件上传未完成，请重试或移除。' : ''
})
const lineIssues = computed(() => lines.value.map(row => checkLine(row, warehouseNames.value, 'booking')))
const lineErrors = computed(() => attempted.value ? lineIssues.value : [])
watch(() => lines.value.length, count => { if (!count) attempted.value = false })
const issue = computed(() => {
  if (loadError.value) return '请先重新读取订单。'
  if (choiceLoading.value) return '正在读取客户和仓库…'
  if (choiceError.value) return '请先重新加载客户和仓库。'
  if (headerIssues.value.customer)
    return lines.value.length ? '商品已添加，请选择客户后保存。' : '请先选择客户，再添加要销售的商品。'
  if (!lines.value.length) return '点击“添加商品”，可以一次选择多种商品。'
  if (headerIssues.value.date || headerIssues.value.number) return headerIssues.value.date || headerIssues.value.number
  const i = lineIssues.value.findIndex(errors => Object.keys(errors).length)
  return i < 0 ? footerIssue.value : '第 ' + (i + 1) + ' 行' + Object.values(lineIssues.value[i])[0]
})
const hint = computed(() => {
  if (loading.value) return '正在读取订单…'
  if (issue.value) return issue.value
  const shortage = plans.value.some(p => p.shortage > 0 && !p.warning)
  if (id.value && !dirty.value)
    return shortage
      ? '审核订单后可先发有货的商品，缺货部分可转采购。'
      : '核对后审核订单，再开销售单。审核订单不扣库存。'
  if (shortage) return '缺货也可以保存，审核后可转采购补货。'
  return id.value ? '先保存修改，再审核订单。' : '核对数量和金额，保存后可继续修改或审核。'
})

function selectCustomer(c: Choice) {
  if (locked.value) return
  customer.value = c.id
  customerName.value = c.name
  showCustomers.value = false
}
function addProducts(products: Product[]) {
  if (locked.value) return
  if (products.length + lines.value.length > 200) {
    ElMessage.warning('每张订单最多添加 200 行商品')
    return
  }
  const warehouse = commonWarehouse.value || ''
  lines.value.push(...products.map(product => ({ key: ++lineKey, ...orderProduct(product, warehouse) })))
  showProducts.value = false
}
function applyWarehouse(value: string) {
  if (!locked.value && (!value || warehouseNames.value.has(value)))
    lines.value.forEach((l) => (l.warehouse = value || ''))
}
function applyTax() {
  if (!locked.value && tax.value != null) lines.value.forEach((l) => (l.taxRate = tax.value))
  showTax.value = false
}
async function save() {
  if (locked.value || choiceLoading.value || choiceError.value) return
  if (issue.value) {
    attempted.value = true
    error.value = ''
    if (footerIssue.value && extras.value) extras.value.open = true
    await focusSalesError(entry.value)
    return
  }
  attempted.value = false
  saving.value = true
  error.value = ''
  try {
    const { pending, ...other } = footer.value
    number.value = number.value.trim()
    const submitted = snapshot.value
    const result = await salesBookApi.saveDraft({
      id: id.value || undefined,
      version: version.value || undefined,
      customer: customer.value,
      number: number.value,
      time: date.value + 'T00:00:00',
      frame: frame.value,
      items: orderItems(lines.value),
      total: net.value,
      actual: actual.value,
      examine: 0,
      state: 0,
      ...other
    })
    if (result.code !== 10000 || !result.data?.id || !result.data.version)
      throw new Error(result.message || '保存未确认，请在销售订单列表核对')
    id.value = result.data.id
    version.value = result.data.version
    saved.value = submitted
    ElMessage.success('销售订单已保存，请核对后审核订单。')
    if (route.path === '/sales-booking' && route.query.orderId !== id.value)
      await router.replace({ path: '/sales-booking', query: { orderId: id.value } })
  } catch (e) {
    error.value = e instanceof Error ? e.message : '保存失败，请重试'
  } finally {
    saving.value = false
  }
}
async function verify(pass: boolean) {
  if (busy.value || !version.value || !id.value || approved.value === pass || dirty.value) return
  error.value = ''
  auditing.value = true
  try {
    if (!pass)
      await ElMessageBox.confirm(
        '反审核后才能修改这张订单，修改完成后需要重新审核。',
        '反审核销售订单',
        { confirmButtonText: '反审核并修改', cancelButtonText: '取消' }
      )
    const result = await salesBookApi.verifySaleOrders({
      ids: [id.value],
      versions: { [id.value]: version.value },
      num: pass ? 1 : 0
    })
    if (result.code !== 10000) throw new Error(result.message || '操作失败，请刷新后核对')
    approved.value = pass
    await nextTick()
    orderHeader.value?.scrollIntoView({ block: 'start' })
    ElMessage.success(pass ? '销售订单已审核' : '已反审核，请修改订单并保存')
  } catch (e) {
    if (e !== 'cancel' && e !== 'close')
      error.value = e instanceof Error ? e.message : '审核操作失败，请重新核对'
  } finally {
    auditing.value = false
  }
}

const hasInput = computed(() => !!(
  customer.value || lines.value.length || date.value !== today() ||
  footer.value.data || footer.value.file !== '[]' || footer.value.people || footer.value.logistics
))
async function newOrder() {
  if (busy.value) return
  if ((!id.value && hasInput.value) || dirty.value) {
    try {
      await ElMessageBox.confirm('新建将清空本页未保存的修改，是否继续？', '新建销售订单', {
        confirmButtonText: '新建订单',
        cancelButtonText: '继续编辑'
      })
    } catch {
      return
    }
  }
  id.value =
    version.value =
    saved.value =
    customer.value =
    customerName.value =
    error.value =
    loadError.value =
      ''
  lines.value = []
  attempted.value = false
  date.value = today()
  number.value = newNumber()
  approved.value = false
  footerKey.value++
  if (route.query.orderId) await router.replace({ path: '/sales-booking' })
}
async function openOrderList() {
  if (!openDocument.inPlace) return openDocument('/sales-booking-report')
  if (!await confirmLeaving()) return
  // The original form stays mounted. Re-read the order, including edits made in the list.
  await openDocument('/sales-booking-report', () => reload(true))
}
async function reload(discardConfirmed = false) {
  const requested = typeof route.query.orderId === 'string' ? route.query.orderId : id.value
  if (!requested || busy.value || (dirty.value && !discardConfirmed)) return
  loading.value = true
  loadError.value = ''
  error.value = ''
  try {
    const response = await salesBookApi.getSaleOrdersList({
      id: requested,
      pageIndex: 1,
      pageSize: 1
    })
    const order = response.data?.rows?.find((r) => r.id === requested)
    if (response.code !== 10000 || !order) throw new Error('未找到该订单，请从销售订单列表重新打开')
    const details = await salesBookApi.getSaleOrderInfo({ number: order.number })
    if (details.code !== 10000) throw new Error(details.message || '无法读取订单明细')
    const items = reviewedLines(order, details.data || [])
    id.value = requested
    version.value = order.version!
    approved.value = Number(order.examine) === 1
    number.value = order.number || ''
    date.value = String(order.time || '').slice(0, 10)
    customer.value = order.customer || ''
    customerName.value = order.customerName || customer.value
    lines.value = items.map((l) => ({
      key: ++lineKey,
      goodsId: l.goods || '',
      productName: l.goodsName || l.goods || '',
      productCode: l.goodsNumber || '',
      spec: '',
      attr: l.attr || '',
      unit: l.unit || '',
      warehouse: l.warehouse || '',
      warehouseName: l.warehouseName,
      price: Number(l.price || 0),
      quantity: Number(l.nums || 0),
      taxRate: Number(l.tax || 0),
      discount: Number(l.discount || 0),
      remark: l.data || ''
    }))
    footerKey.value++
    await nextTick()
    if (documentFormRef.value) restoreOrderFooter(documentFormRef.value.formdata, order)
    await nextTick()
    saved.value = snapshot.value
  } catch (e) {
    loadError.value = e instanceof Error ? e.message : '读取订单失败'
  } finally {
    loading.value = false
  }
}
function enter() {
  void loadChoices()
  if (id.value || route.query.orderId) void reload()
}
useEntryDraft('sales-booking', !openDocument.embedded && !route.query.orderId,
  () => id.value || (!customer.value && !lines.value.length) ? null : ({
    rows: lines.value, customer: customer.value, name: customerName.value,
    number: number.value, date: date.value, remarks: documentFormRef.value?.formdata.remarks || '',
    arrival: documentFormRef.value?.formdata.arrivalDate
  }),
  draft => {
    if (id.value || lines.value.length || !draft.number || draft.rows.length > 200) return false
    customer.value = draft.customer
    customerName.value = draft.name
    number.value = draft.number
    date.value = draft.date
    lines.value = draft.rows.map(row => ({ ...row, key: ++lineKey }))
    void nextTick(() => {
      if (!documentFormRef.value) return
      documentFormRef.value.formdata.remarks = draft.remarks
      if (draft.arrival) documentFormRef.value.formdata.arrivalDate = draft.arrival
    })
    return true
  })

onMounted(enter)
onDeactivated(() => {
  showProducts.value = false
  showCustomers.value = false
  showTax.value = false
})
usePageRevisit(() => { enter(); refreshPlan() })
</script>

<style scoped>
.sales-entry {
  padding: 0;
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 10px;
  color: var(--el-text-color-primary);
}
.panel {
  background: var(--el-bg-color);
  border: 1px solid var(--psi-border);
  border-radius: 14px;
  box-shadow: var(--psi-shadow);
  padding: 16px 20px;
}
.section-title,
.tools,
.bulk,
.next,
.line-extras {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}
h3 {
  font-weight: 600;
  margin: 0;
  font-size: 16px;
}
.tools,
.view-options {
  margin-left: auto;
}
.tools :deep(.el-button),
.section-title :deep(.el-button + .el-button) {
  margin: 0;
}
.header-form {
  display: grid;
  grid-template-columns: 1.4fr 1fr 1fr;
  gap: 18px;
  padding: 10px 0 14px;
}
.header-form label,
.sale-line > label,
.line-total,
.product {
  display: grid;
  min-width: 0;
  gap: 6px;
  align-content: start;
}
label,
.line-total,
.hint,
small,
.line-extras {
  font-size: 13px;
  color: var(--el-text-color-regular);
}
.goods-tools {
  border-top: 1px solid var(--el-border-color-lighter);
  padding: 12px 0 10px;
}
.header-form :deep(.el-input__wrapper),
.order-details :deep(.el-input__wrapper),
.order-details :deep(.el-select__wrapper) {
  min-height: 38px;
}
.order-details :deep(.form-section) {
  padding: 0;
  border: 0;
  box-shadow: none;
}
.order-details { padding-block: 14px; }
.order-details.field-error { border-color: var(--el-color-danger); }
.order-details summary { cursor: pointer; font-size: 14px; font-weight: 600; }
.order-details summary span { margin-left: 12px; font-size:13px; font-weight:400; color:var(--el-text-color-regular); }
.order-details[open] summary { margin-bottom: 14px; }
.bulk-tools { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
.next strong {
  font-size: 16px;
  font-weight: 600;
}
.next .el-button {
  height: 38px;
}
.line-grid {
  display: grid;
  gap: 10px;
}
.sale-line {
  display: grid;
  grid-template-columns: minmax(165px, 1.65fr) minmax(150px, 1.25fr) 1fr 1fr 1fr 44px;
  gap: 12px;
  align-items: center;
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
  padding: 12px 14px;
}
@container (min-width:951px) {
  .sale-line:has(.line-tax) {
    grid-template-columns: minmax(140px, 1.3fr) minmax(150px, 1.3fr) 1fr 1fr .72fr 1fr 44px;
  }
}
.sale-line :deep(.el-input-number),
.sale-line :deep(.el-select-v2) {
  width: 100%;
}
.sale-line :deep(.el-input-number .el-input__inner) {
  text-align: left;
}
.sale-line :deep(.is-disabled .el-input__inner) {
  -webkit-text-fill-color: var(--el-text-color-primary);
}
.product,
.line-total strong,
.warehouse span {
  font-size: 14px;
  overflow-wrap: anywhere;
  color: var(--el-text-color-primary);
}
.line-total strong,
.warehouse span {
  line-height: 32px;
}
.allocation-help, .allocation {
  display: flex;
  align-items: center;
  gap: 6px 12px;
  flex-wrap: wrap;
  font-size: 13px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
.allocation-help { color: var(--el-text-color-regular); margin: 6px 0 12px; }
.allocation-help .el-button { margin: 0; }
.allocation {
  grid-column: 1/-1;
  padding: 5px 10px;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary-dark-2);
  border-radius: 6px;
}
.allocation.short { background: var(--el-color-warning-light-9); color: var(--el-color-warning-dark-2); }
.line-extras {
  grid-column: 1/-1;
}
.line-extras label {
  display: flex;
  align-items: center;
  gap: 6px;
}
.line-extras :deep(.el-input-number) {
  width: 110px;
}
.line-extras > .el-input {
  flex: 1;
  min-width: 160px;
}
.next {
  box-shadow: var(--psi-shadow);
  justify-content: space-between;
  border-color: var(--el-color-primary-light-8);
  padding: 12px 20px;
  background: var(--el-color-primary-light-9);
}
@container (min-width: 820px) {
  .panel:has(.sale-line) ~ .next {
    position: sticky;
    bottom: 0;
    z-index: 4;
    box-shadow: 0 -4px 16px #24434b08;
  }
  .order-details :deep(input) {
    scroll-margin-bottom: 120px;
  }
}
.next > div {
  flex: 1 1 280px;
}
.next .el-button {
  min-width: 120px;
}
.hint {
  margin-top: 4px;
  line-height: 1.5;
}
.step-label {
  font-weight: 600;
  color: var(--el-color-primary-dark-2);
  margin-right: 8px;
}
.error {
  color: var(--el-color-danger);
}
@container (max-width:950px) {
  .sale-line {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .product {
    grid-column: 1/3;
  }
  .warehouse {
    grid-column: 3/5;
  }
  .sale-line > .el-button {
    grid-area: 1/4;
    justify-self: end;
  }
  .sale-line:has(> .el-button) > .warehouse {
    grid-column: 2/4;
  }
  .sale-line:has(> .el-button) > .product {
    grid-column: 1;
  }
}
@container (max-width:660px) {
  .panel {
    padding: 14px;
  }
  .header-form,
  .sale-line {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .header-form label:first-child,
  .sale-line > .warehouse,
  .sale-line:has(> .el-button) > .warehouse {
    grid-column: 1/-1;
  }
  .sale-line > .el-button {
    grid-area: 1/2;
  }
  .tools {
    margin-left: 0;
  }
}
@container (max-width:420px) {
  .header-form {
    grid-template-columns: 1fr;
  }
  .next .el-button {
    width: 100%;
  }
  .bulk {
    width: 100%;
  }
}
</style>
