<template>
  <section class="receipt-workspace settlement-workspace">
    <div v-show="!editorVisible" class="settlement-list">
      <SettlementRegister ref="register" type="receipt" :api="api" :busy="busy"
        :register="workspacePath.endsWith('-report')" @create="newDraft" @open="openDocument" @import="importVisible = true" />
      <el-alert v-if="listError" :title="listError" type="error" :closable="false" show-icon />
    </div>
    <DocumentPanel v-if="editorVisible" class="settlement-editor receipt-editor"
      :title="id ? '收款单详情' : '新建收款草稿'" :busy="busy" managed hide-close
      :back="navigate.embedded ? '返回上一步' : '返回收款单列表'" @close="closeEditor">
      <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
      <strong v-if="saleSource">来源销售单 {{ saleSource.number }}</strong>
      <div ref="editor" class="settlement-fields">
      <el-form label-position="top" :disabled="busy || approved || rereadRequired" class="receipt-form">
        <el-form-item label="收款单编号"><el-input readonly :title="form.number" :model-value="form.number" aria-label="收款单编号" maxlength="32" /></el-form-item>
        <el-form-item label="收款时间" required :class="{ 'cash-error': errors.time }">
          <el-date-picker :automatic-dropdown="!errors.time" :aria-invalid="errors.time" v-model="form.time" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" placeholder="选择收款时间" />
          <small v-if="errors.time">请选择收款时间</small>
        </el-form-item>
        <el-form-item label="客户" required :class="{ 'cash-error': errors.partner }">
          <el-select :aria-invalid="errors.partner" v-model="form.customer" :disabled="!!saleSource || busy || approved || rereadRequired" filterable remote :remote-method="searchCustomers" :loading="customerLoading" placeholder="输入客户名称或编号搜索" @visible-change="$event && searchCustomers('')"><el-option v-for="option in customerOptions" :key="option.id" :value="option.id" :label="option.number ? `${option.name}（${option.number}）` : option.name" /></el-select>
          <small v-if="errors.partner">请选择客户</small>
        </el-form-item>
        <el-form-item label="单据备注"><el-input v-model="form.data" aria-label="收款备注" maxlength="256" /></el-form-item>
      </el-form>
      <p v-if="optionHint" class="help">{{ optionHint }}</p>
      <div class="section-heading"><h3>本次实际收款账户</h3><el-button v-if="!approved" :disabled="busy || rereadRequired" @click="form.details.push(blankLine())">添加账户明细</el-button></div>
      <el-table :data="form.details" border>
        <el-table-column min-width="220">
          <template #header><span class="cash-required">结算账户</span></template>
          <template #default="{ row, $index }">
            <div :class="{ 'cash-error': errors.details[$index]?.account }">
              <el-select :aria-label="'第 ' + ($index + 1) + ' 行结算账户'" :aria-invalid="errors.details[$index]?.account" v-model="row.account" :disabled="busy || approved || rereadRequired" filterable remote :remote-method="searchAccounts" :loading="accountLoading" placeholder="输入账户名称或编号搜索" @visible-change="$event && searchAccounts('')"><el-option v-for="option in accountOptions" :key="option.id" :value="option.id" :label="option.number ? `${option.name}（${option.number}）` : option.name" /></el-select>
              <small v-if="errors.details[$index]?.account">请选择结算账户</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column width="185">
          <template #header><span class="cash-required">收款金额</span></template>
          <template #default="{ row, $index }">
            <div :class="{ 'cash-error': errors.details[$index]?.money }">
              <el-input-number v-model="row.money" placeholder="本次实收金额" :precision="4" :controls="false"
                :aria-label="'第 ' + ($index + 1) + ' 行收款金额'" :aria-invalid="errors.details[$index]?.money"
                :disabled="busy || approved || rereadRequired" />
              <small v-if="errors.details[$index]?.money">{{ Number(row.money) > 99999999.9999 ? '金额整数最多 8 位' : '请填写大于 0 的金额' }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="结算号" min-width="140"><template #default="{ row }"><el-input v-model="row.settle" maxlength="256" :disabled="busy || approved || rereadRequired" /></template></el-table-column>
        <el-table-column label="明细备注" min-width="150"><template #default="{ row }"><el-input v-model="row.data" maxlength="256" :disabled="busy || approved || rereadRequired" /></template></el-table-column>
        <el-table-column v-if="!approved" label="操作" width="80"><template #default="{ $index }"><el-button link type="danger" :disabled="busy || rereadRequired || form.details.length < 2" @click="form.details.splice($index, 1)">移除</el-button></template></el-table-column>
      </el-table>
      </div>
      <p class="amount">实际收款合计：{{ cash.toFixed(4) }}</p>
      <template v-if="plan && !approved && !dirty && !rereadRequired">
        <div class="section-heading"><h3>核对原销售款与退货抵扣</h3><span>待收销售 {{ plan.invoiceTotal }} − 可用退货抵扣 {{ plan.creditTotal }} = 净应收 {{ plan.receivableNet }}</span></div>
        <p>{{ saleSource ? '优先核对来源销售单 ' + saleSource.number + ' 的本次金额。' : '系统按先旧后新建议分配，可调整各单金额。' }}结清净应收时请同时核对全部退货抵扣。</p>
        <el-table :data="allocationRows" border>
          <el-table-column label="原单类型" width="130"><template #default="{ row }">{{ row.type === 'sell' ? '销售单' : '销售退货单' }}</template></el-table-column>
          <el-table-column label="原单编号" min-width="190"><template #default="{ row }"><el-button link type="primary" :disabled="busy" @click="viewOriginal(row)">{{ row.number }}</el-button></template></el-table-column>
          <el-table-column prop="remaining" label="剩余可核销 / 抵扣" width="170" />
          <el-table-column label="本次核销 / 抵扣" min-width="190"><template #default="{ row }"><el-input-number v-model="row.chosen" :min="0" :max="Number(row.remaining)" :precision="4" :controls="false" :disabled="busy" /></template></el-table-column>
        </el-table>
        <p class="amount">销售核销减退货抵扣：{{ allocationNet.toFixed(4) }}；实际收款：{{ cash.toFixed(4) }}</p>
      </template>
      <template v-if="document?.allocations.length"><h3>已入账原单核销记录</h3><el-table :data="document.allocations" border><el-table-column label="原单编号" min-width="210"><template #default="{ row }"><el-button link :disabled="busy" @click="viewOriginal({ type: row.type, number: row.sourceNumber, id: row.source })">{{ row.sourceNumber }}</el-button></template></el-table-column><el-table-column label="来源类型"><template #default="{ row }">{{ row.type === 'sell' ? '销售单' : row.type === 'sre' ? '销售退货单' : '历史关联单据' }}</template></el-table-column><el-table-column prop="money" label="核销金额（负数为退货抵扣）" min-width="220" /></el-table></template>
      <template v-if="document?.expenses?.length"><h3>关联费用（需先处理后才能反审核）</h3><el-table :data="document.expenses" border><el-table-column prop="id" label="费用记录ID" min-width="230" /><el-table-column prop="expenseName" label="费用类别" /><el-table-column prop="money" label="金额" /><el-table-column prop="data" label="备注" /></el-table></template>
      <template v-if="document?.invoices?.length"><h3>关联发票</h3><el-table :data="document.invoices" border><el-table-column prop="number" label="发票号码" /><el-table-column prop="title" label="发票抬头" /><el-table-column prop="money" label="金额" /></el-table></template>
      <template #actions>
        <div class="settlement-actions">
          <span role="status">{{ nextStep }}</span>
          <el-button v-if="approved && !rereadRequired" type="warning" link :disabled="busy" @click="settle(0)">反审核并撤销本次收款</el-button>
          <el-button v-if="id && !approved && !rereadRequired" type="danger" link :disabled="busy || dirty" @click="remove">删除草稿</el-button>
          <el-button v-if="id" :type="rereadRequired ? 'primary' : 'default'" :link="!rereadRequired" :disabled="busy" @click="reloadDocument">重新读取</el-button>
          <el-button :type="approved && !saleSource && !rereadRequired ? 'primary' : 'default'" :disabled="busy" @click="closeEditor">关闭</el-button>
          <el-button v-if="saleSource" :type="approved && !rereadRequired ? 'primary' : 'default'" :disabled="busy" @click="backToSale">返回销售单</el-button>
          <template v-if="!approved && !rereadRequired">
            <el-button v-if="!plan || dirty" :type="!id || dirty ? 'primary' : 'default'" :loading="busy" @click="save">{{ id ? '保存草稿修改' : '保存收款草稿' }}</el-button>
            <el-button v-if="id" :type="dirty || plan ? 'default' : 'primary'" :disabled="busy" @click="previewSettlement">核对结算方案</el-button>
            <el-button v-if="plan && !dirty" type="primary" :disabled="busy" @click="settle(1)">确认收款并核销</el-button>
          </template>
        </div>
      </template>
    </DocumentPanel>
    <ReceiptImportDialog v-model="importVisible" @saved="importSaved" />
  </section>
</template>

<script setup lang="ts">
import { generateBillNumber } from '@/utils/billNumber'
import { computed, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter, onBeforeRouteUpdate, onBeforeRouteLeave, type RouteLocationNormalized } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { receiptWorkflow as api, type ReceiptDocument, type ReceiptPlan, type ReceiptAllocation } from '@/apis/finance/receiptWorkflow'
import { saleOrderApi } from '@/apis/sales/order'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import SettlementRegister from '../SettlementRegister.vue'
import { useSettlementFields } from '../settlementFields'
import ReceiptImportDialog from './ReceiptImportDialog.vue'

type Line = { id?: string; pid?: string; account: string; money?: number; settle: string; data: string }
type Option = { id: string; name: string; number: string }
type AllocationRow = ReceiptAllocation & { chosen: number }
const route = useRoute(), router = useRouter()
const navigate = useDocumentNavigation()
const workspacePath = route.path
const saleSource = ref<{ id: string; number: string; customer: string; customerName: string }>()
const register = ref<InstanceType<typeof SettlementRegister>>()
const listError = ref('')
const busy = ref(false), editorVisible = ref(false), importVisible = ref(false), error = ref(''), id = ref(''), rereadRequired = ref(false)
const document = shallowRef<ReceiptDocument>(), plan = shallowRef<ReceiptPlan>(), allocationRows = ref<AllocationRow[]>([])
const form = reactive({ number: '', customer: '', time: '', data: '', details: [] as Line[] })
const customerOptions = ref<Option[]>([]), accountOptions = ref<Option[]>([]), customerLoading = ref(false), accountLoading = ref(false), optionHint = ref('')
const { editor, attempted, errors, invalid, validate } = useSettlementFields(form, () => form.customer)
const clean = ref('')
let customerRequest = 0, accountRequest = 0
const snapshot = () => JSON.stringify(form)
const dirty = computed(() => snapshot() !== clean.value)
const approved = computed(() => document.value?.header.examine === 1)
const nextStep = computed(() => {
  if (rereadRequired.value) return '请重新读取最新状态，避免重复收款。'
  if (approved.value) {
    const state = Number(document.value?.header.nucleus)
    const status = state === 2 ? '已核销' : state === 1 ? '部分核销' : '待核销'
    return '收款单已审核，' + status + '。' + (saleSource.value ? '可返回销售单查看。' : '可以关闭。')
  }
  if (invalid.value) return '请补全标红的内容，再保存草稿。'
  if (!id.value) return saleSource.value
    ? '已带入客户。请填写本次实收金额和账户，再保存草稿。'
    : '选择客户和账户，填写实际收款金额后保存。退货抵扣稍后核对。'
  if (dirty.value) return '请先保存草稿修改，再核对结算方案。'
  if (!plan.value) return '草稿尚未入账。点击“核对结算方案”检查原单和金额。'
  if (missingSaleAmount.value) return '请为来源销售单填写本次核销金额。'
  if (Math.abs(allocationNet.value - cash.value) > 0.000001) return '请调整核销金额，扣除退货抵扣后应等于实际收款。'
  return '核对账户和原单，点击“确认收款并核销”后才会入账。'
})
const cash = computed(() => form.details.reduce((sum, line) => sum + Number(line.money || 0), 0))
const allocationNet = computed(() => allocationRows.value.reduce((sum, row) => sum + (row.type === 'sell' ? 1 : -1) * Number(row.chosen || 0), 0))
const missingSaleAmount = computed(() => !!saleSource.value && !allocationRows.value.some(row =>
  row.type === 'sell' && row.id === saleSource.value?.id && row.chosen > 0
))
function blankLine(): Line { return { account: '', settle: '', data: '' } }
function today() { const now = new Date();return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}` }
async function newDraft() {
  if (busy.value) return
  if (route.query.receipt || route.query.sale) {
    if (await router.replace({ path: route.path, query: {} })) return
  }
  resetDraft()
}
function resetDraft() {
  saleSource.value = undefined
  attempted.value = false
  customerRequest++;accountRequest++
  customerLoading.value = accountLoading.value = false
  listError.value = ''
  id.value = '';document.value = undefined;plan.value = undefined;allocationRows.value = [];rereadRequired.value = false;error.value = '';optionHint.value = ''
  Object.assign(form, { number: generateBillNumber('SKD'), time: today() + ' ' + new Date().toTimeString().slice(0, 8), customer: '', data: '', details: [blankLine()] });clean.value = snapshot();customerOptions.value = [];accountOptions.value = [];editorVisible.value = true
}
async function readSale(sale: string) {
  const result = await saleOrderApi.getDocument(sale)
  const header = result?.data?.header
  if (result?.code !== 10000 || !header || header.id !== sale || !header.number || !header.customer || !header.customerName) {
    throw new Error(result?.code !== 10000 && result?.message || '无法核实销售单和客户，请返回销售单重新选择。')
  }
  if (Number(header.examine) !== 1) throw new Error('销售单尚未审核出库，暂时不能收款。')
  if (![0, 1].includes(Number(header.nucleus)) || !(Number(header.actual) > Number(header.money))) {
    throw new Error('销售单已结清或应收状态有变化，请返回销售单核实。')
  }
  return { id: sale, number: header.number, customer: header.customer, customerName: header.customerName }
}
async function fromSale(sale: string) {
  if (busy.value) return
  busy.value = true
  listError.value = ''
  editorVisible.value = false
  try {
    const source = await readSale(sale)
    if (route.path !== workspacePath || route.query.sale !== sale || route.query.receipt) return
    resetDraft()
    saleSource.value = source
    form.customer = source.customer
    customerOptions.value = [{ id: source.customer, name: source.customerName, number: '' }]
    clean.value = snapshot()
  } catch (failure) { listError.value = extractErrorMessage(failure) }
  finally { busy.value = false }
}
async function backToSale() {
  if (!saleSource.value || busy.value) return
  if (await navigate.back()) return
  await navigate({ path: '/sales-order-report', query: { sale: saleSource.value.id, number: saleSource.value.number } })
}
async function openDocument(identifier: string) {
  if (busy.value) return
  attempted.value = false
  customerRequest++;accountRequest++
  customerLoading.value = accountLoading.value = false
  listError.value = '';optionHint.value = ''
  busy.value = true;error.value = '';plan.value = undefined
  try {
    const result = await api.document(identifier)
    const sale = route.query.receipt === identifier ? route.query.sale : undefined
    if (typeof sale === 'string' && sale && result.header.examine !== 1) {
      const source = await readSale(sale)
      if (source.customer !== result.header.customer) throw new Error('销售单与收款草稿客户不一致，请从收款列表重新选择。')
      saleSource.value = source
    } else {
      const linked = sale && result.allocations.find(row => row.type === 'sell' && row.source === sale && row.sourceNumber)
      saleSource.value = linked ? { id: linked.source, number: linked.sourceNumber, customer: result.header.customer, customerName: result.header.customerName } : undefined
    }
    id.value = identifier;document.value = result
    Object.assign(form, { number: result.header.number, customer: result.header.customer, time: result.header.timeText, data: result.header.data || '', details: result.items.map(row => ({ id: row.id, pid: row.pid, account: row.account, money: Number(row.money), settle: row.settle || '', data: row.data || '' })) })
    customerOptions.value = [{ id: result.header.customer, name: result.header.customerName, number: '' }]
    accountOptions.value = result.items.map(row => ({ id: row.account, name: row.accountName, number: row.accountNumber }))
    clean.value = snapshot();rereadRequired.value = false;editorVisible.value = true
    if(route.query.receipt !== identifier) await router.replace({ path: route.path, query: { receipt: identifier } })
  } catch (failure) {
    error.value = extractErrorMessage(failure)
    if (id.value !== identifier || route.query.sale !== saleSource.value?.id) editorVisible.value = false
    if (editorVisible.value) rereadRequired.value = true
    if (!editorVisible.value) listError.value = error.value
    ElMessage.error(error.value)
  }
  finally { busy.value = false }
}
async function closeEditor() {
  if (busy.value || await navigate.back()) return
  if (dirty.value) {
    try { await ElMessageBox.confirm('有未保存的修改，关闭将放弃这些输入。', '关闭收款单', { type: 'warning' }) }
    catch { return }
  }
  clean.value = snapshot()
  editorVisible.value = false
  if (route.query.receipt || route.query.sale) await router.replace({ path: route.path, query: {} })
}
async function reloadDocument() { if (busy.value || !id.value) return;if (dirty.value) { try { await ElMessageBox.confirm('重新读取将放弃未保存输入，请确认。', '读取最新收款单') } catch { return } } await openDocument(id.value) }
async function searchOptions(kind: 'customer' | 'account', keyword: string) {
  const current = kind === 'customer' ? ++customerRequest : ++accountRequest
  const active = kind === 'customer' ? customerLoading : accountLoading;active.value = true
  try { const result = await api.options(kind, keyword, id.value || undefined);if (current !== (kind === 'customer' ? customerRequest : accountRequest)) return;const target = kind === 'customer' ? customerOptions : accountOptions;target.value = [...result.rows, ...target.value.filter(old => (kind === 'customer' ? form.customer === old.id : form.details.some(row => row.account === old.id)) && !result.rows.some(row => row.id === old.id))];optionHint.value = result.hasMore ? '符合条件的选项超过50条，请输入更完整的名称或编号继续搜索。' : '' }
  catch (failure) { if (current === (kind === 'customer' ? customerRequest : accountRequest)) error.value = extractErrorMessage(failure) }
  finally { if (current === (kind === 'customer' ? customerRequest : accountRequest)) active.value = false }
}
const searchCustomers = (keyword: string) => searchOptions('customer', keyword)
const searchAccounts = (keyword: string) => searchOptions('account', keyword)
async function save() {
  if (busy.value || approved.value || rereadRequired.value) return
  error.value = ''
  if (!form.number.trim()) { error.value = '单据编号缺失，请重新开单';return }
  if (!form.details.length) { error.value = '请添加账户明细';return }
  if (!validate()) return
  busy.value = true;error.value = '';plan.value = undefined
  let saved = false
  try {
    const lines = form.details.map(({ money, ...line }) => ({ ...line, amount: money }))
    const body = { number: form.number, time: form.time, customer: form.customer, data: form.data,
      ...(id.value ? { version: document.value?.version, details: lines } : { file: [], info: lines }) }
    const identifier = await api.save(id.value || undefined, body)
    id.value = identifier
    rereadRequired.value = true
    saved = true
    clean.value = snapshot()
    await router.replace({ path: route.path, query: { receipt: identifier, sale: saleSource.value?.id } })
    ElMessage.success('收款草稿已保存，尚未入账或增加余额')
  }
  catch (failure) { error.value = extractErrorMessage(failure) }
  finally { busy.value = false }
  if (saved) { await openDocument(id.value);await register.value?.loadList() }
}
function needsSaved() { if (dirty.value) { error.value = '请先保存未提交的修改，再核对或处理收款';return true }return false }
async function previewSettlement() {
  if (busy.value || !id.value || approved.value || rereadRequired.value || needsSaved()) return
  busy.value = true;error.value = '';plan.value = undefined
  try {
    const result = await api.preview(id.value)
    if (result.version !== document.value?.version) throw new Error('收款单已变化，请重新读取核对，本次未收款')
    const rows = result.documents.map(row => ({ ...row,
      chosen: Math.abs(Number(result.allocations.find(line => line.id === row.id && line.type === row.type)?.money || 0)) }))
    if (saleSource.value) {
      const index = rows.findIndex(row => row.type === 'sell' && row.id === saleSource.value?.id)
      if (index < 0 || !(Number(rows[index].remaining) > 0)) throw new Error('来源销售单已不在可核销列表中，请返回销售单核实。本次未收款。')
      const [source] = rows.splice(index, 1)
      // 结清时保留后端计算的全部退货抵扣。部分收款不沿用其他旧单的建议分配。
      if (Math.abs(Number(result.receivableNet) - cash.value) > 0.000001) {
        rows.forEach(row => { row.chosen = 0 })
        source.chosen = Math.min(Number(source.remaining), cash.value)
      }
      rows.unshift(source)
    }
    allocationRows.value = rows
    plan.value = result
  }
  catch (failure) { error.value = extractErrorMessage(failure) }
  finally { busy.value = false }
}
async function settle(target: 0 | 1) {
  if (busy.value || !id.value || !document.value || rereadRequired.value || needsSaved()) return
  if (target && missingSaleAmount.value) { error.value = '请为来源销售单填写本次核销金额。';return }
  if (target && (!plan.value || Math.abs(allocationNet.value - cash.value) > 0.000001)) { error.value = '请核对结算方案，销售核销减退货抵扣必须等于实际收款';return }
  const reviewed = document.value.version, identifier = id.value, input = snapshot(), selected = JSON.stringify(allocationRows.value)
  const numbers = allocationRows.value.filter(row => row.chosen > 0).map(row => row.number).join('、')
  try { await ElMessageBox.confirm(target ? `将实际收款 ${cash.value} 元，核销 ${numbers}。请确认账户和原单。` : '将扣回本次入账金额并恢复客户应收，同时撤销本次原单核销。有关联费用、发票等时需先处理。', target ? '确认收款入账' : '确认反审核收款', { type: 'warning' }) } catch { return }
  if (busy.value || id.value !== identifier || document.value?.version !== reviewed || snapshot() !== input || JSON.stringify(allocationRows.value) !== selected) { error.value = '收款内容或结算方案已变化，请重新核对';return }
  busy.value = true;error.value = '';let completed = false
  try { const allocations = target ? JSON.parse(selected).filter((row: AllocationRow) => row.chosen > 0).map((row: AllocationRow) => ({ ...row, money: row.type === 'sell' ? row.chosen : -row.chosen })) : undefined;await api.settle(identifier, target, reviewed, allocations);rereadRequired.value = true;plan.value = undefined;completed = true;ElMessage.success(target ? '实际收款及原单核销已完成' : '本次收款及核销已撤销') }
  catch (failure) { error.value = extractErrorMessage(failure) }
  finally { busy.value = false }
  if (completed) { await openDocument(identifier);await register.value?.loadList() }
}
async function remove() {
  if (busy.value || !id.value || !document.value || needsSaved()) return
  const identifier = id.value, reviewed = document.value.version
  try { await ElMessageBox.confirm('将删除这张未入账收款草稿，保留操作历史。', '删除收款草稿', { type: 'warning' }) } catch { return }
  if (busy.value || id.value !== identifier || document.value?.version !== reviewed || dirty.value) return
  busy.value = true;error.value = ''
  try { await api.remove(identifier, reviewed);editorVisible.value = false;id.value = '';document.value = undefined;busy.value = false;await router.replace({ path: route.path, query: {} });ElMessage.success('收款草稿已删除');await register.value?.loadList() }
  catch (failure) { error.value = extractErrorMessage(failure) }
  finally { busy.value = false }
}
function viewOriginal(row: { type: string; number: string; id: string }) {
  if (busy.value) return
  if (!row.id || !['sell', 'sre'].includes(row.type)) {
    ElMessage.warning('缺少有效的原单关联，请按编号核实。')
    return
  }
  void navigate(row.type === 'sell'
    ? { path: '/sales-order-report', query: { sale: row.id, number: row.number } }
    : { path: '/sales-return-report', query: { draft: row.id } })
}
async function importSaved(ids: string[]) {
  if (ids.length === 1) {
    await register.value?.loadList()
    await openDocument(ids[0])
  } else {
    await register.value?.reset()
  }
}
async function allowNavigation(to: RouteLocationNormalized) {
  if (to.path === workspacePath && (to.query.receipt || '') === id.value && to.query.sale === saleSource.value?.id) return true
  if (busy.value) return false
  if (editorVisible.value && dirty.value) { try { await ElMessageBox.confirm('页面将切换，有未保存的收款输入。确认放弃这些修改？', '离开收款单', { type: 'warning' }) } catch { return false } }
  return true
}
onBeforeRouteUpdate(allowNavigation)
onBeforeRouteLeave(allowNavigation)
function syncEditor() {
  if (route.path !== workspacePath) { editorVisible.value = false;return }
  const { receipt, sale } = route.query
  if (typeof receipt === 'string' && receipt) {
    if (receipt !== id.value || !editorVisible.value || sale !== saleSource.value?.id) void openDocument(receipt)
  } else if (typeof sale === 'string' && sale) {
    void fromSale(sale)
  } else {
    editorVisible.value = false
    saleSource.value = undefined
    plan.value = undefined
  }
}
watch(() => [route.path, route.query.receipt, route.query.sale], syncEditor)
onMounted(syncEditor)
</script>

<style scoped src="../settlement.css"></style>
