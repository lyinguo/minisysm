<template>
  <section class="payment-workspace settlement-workspace">
    <div v-show="!editorVisible" class="settlement-list">
      <SettlementRegister ref="register" type="payment" :api="api" :busy="busy"
        :register="workspacePath.endsWith('-report')" @create="newDraft" @open="openDocument" @import="importVisible = true" />
      <el-alert v-if="listError" :title="listError" type="error" :closable="false" show-icon />
    </div>
    <DocumentPanel v-if="editorVisible" class="settlement-editor payment-editor" :data-payment-id="id"
      :title="id ? '付款单详情' : '新建付款草稿'" :busy="busy" managed hide-close
      :back="navigate.embedded ? '返回上一步' : '返回付款单列表'" @close="closeEditor">
      <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
      <strong v-if="target">指定采购单 {{ target.number }}</strong>
      <div ref="editor" class="settlement-fields">
      <el-form label-position="top" :disabled="busy || approved || rereadRequired" class="payment-form">
        <el-form-item label="付款单编号"><el-input readonly :title="form.number" :model-value="form.number" aria-label="付款单编号" maxlength="32" /></el-form-item>
        <el-form-item label="付款日期" required :class="{ 'cash-error': errors.time }">
          <el-date-picker :automatic-dropdown="!errors.time" :aria-invalid="errors.time" v-model="form.time" type="date" value-format="YYYY-MM-DD" placeholder="选择付款日期" />
          <small v-if="errors.time">请选择付款日期</small>
        </el-form-item>
        <el-form-item label="供应商" required :class="{ 'cash-error': errors.partner }">
          <el-select :aria-invalid="errors.partner" v-model="form.supplier" :disabled="!!target || busy || approved || rereadRequired" filterable remote :remote-method="searchSuppliers" :loading="supplierLoading" placeholder="输入供应商名称或编号搜索" @visible-change="$event && searchSuppliers('')"><el-option v-for="option in supplierOptions" :key="option.id" :value="option.id" :label="option.number ? `${option.name}（${option.number}）` : option.name" /></el-select>
          <small v-if="errors.partner">请选择供应商</small>
        </el-form-item>
        <el-form-item label="单据备注"><el-input v-model="form.data" aria-label="付款备注" maxlength="256" /></el-form-item>
      </el-form>
      <p v-if="optionHint" class="help">{{ optionHint }}</p>
      <div class="section-heading"><h3>本次实际付款账户</h3><el-button v-if="!approved" :disabled="busy || rereadRequired" @click="form.details.push(blankLine())">添加账户明细</el-button></div>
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
          <template #header><span class="cash-required">付款金额</span></template>
          <template #default="{ row, $index }">
            <div :class="{ 'cash-error': errors.details[$index]?.money }">
              <el-input-number v-model="row.money" placeholder="本次实付金额" :precision="4" :controls="false"
                :aria-label="'第 ' + ($index + 1) + ' 行付款金额'" :aria-invalid="errors.details[$index]?.money"
                :disabled="busy || approved || rereadRequired" />
              <small v-if="errors.details[$index]?.money">{{ Number(row.money) > 99999999.9999 ? '金额整数最多 8 位' : '请填写大于 0 的金额' }}</small>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="结算号" min-width="140"><template #default="{ row }"><el-input v-model="row.settle" maxlength="256" :disabled="busy || approved || rereadRequired" /></template></el-table-column>
        <el-table-column label="明细备注" min-width="150"><template #default="{ row }"><el-input v-model="row.data1" maxlength="256" :disabled="busy || approved || rereadRequired" /></template></el-table-column>
        <el-table-column v-if="!approved" label="操作" width="80"><template #default="{ $index }"><el-button link type="danger" :disabled="busy || rereadRequired || form.details.length < 2" @click="form.details.splice($index, 1)">移除</el-button></template></el-table-column>
      </el-table>
      </div>
      <p class="amount">实际付款合计：{{ cash.toFixed(4) }}</p>
      <template v-if="plan && !approved && !dirty && !rereadRequired">
        <h3 v-if="target">本单待付 {{ allocationRows[0]?.remaining }} 元 · 本次支付 {{ cash.toFixed(4) }} 元</h3>
        <div v-else class="section-heading"><h3>核对原采购款与退货抵扣</h3><span>待付采购 {{ plan.invoiceTotal }} − 可用退货抵扣 {{ plan.creditTotal }} = 净应付 {{ plan.payableNet }}</span></div>
        <p v-if="!target">系统按先旧后新建议分配。可调整每张原单的本次金额；采购核销减退货抵扣必须等于实际付款。结清净应付时应同时处理全部剩余退货抵扣。</p>
        <el-table :data="allocationRows" border>
          <el-table-column label="原单类型" width="130"><template #default="{ row }">{{ row.type === 'buy' ? '采购单' : '采购退货单' }}</template></el-table-column>
          <el-table-column label="原单编号" min-width="190"><template #default="{ row }"><el-button link type="primary" :disabled="busy" @click="viewOriginal(row)">{{ row.number }}</el-button></template></el-table-column>
          <el-table-column prop="remaining" label="剩余可核销 / 抵扣" width="170" />
          <el-table-column label="本次核销 / 抵扣" min-width="190"><template #default="{ row }"><el-input-number v-model="row.chosen" :min="0" :max="Number(row.remaining)" :precision="4" :controls="false" :disabled="busy || !!target" /></template></el-table-column>
        </el-table>
        <p class="amount">采购核销减退货抵扣：{{ allocationNet.toFixed(4) }}；实际付款：{{ cash.toFixed(4) }}</p>
      </template>
      <template v-if="document?.allocations.length"><h3>已入账原单核销记录</h3><el-table :data="document.allocations" border><el-table-column label="原单编号" min-width="210"><template #default="{ row }"><el-button link :disabled="busy" @click="viewOriginal({ type: row.type, number: row.sourceNumber, id: row.source })">{{ row.sourceNumber }}</el-button></template></el-table-column><el-table-column label="来源类型"><template #default="{ row }">{{ row.type === 'buy' ? '采购单' : row.type === 'bre' ? '采购退货单' : '历史关联单据' }}</template></el-table-column><el-table-column prop="money" label="核销金额（负数为退货抵扣）" min-width="220" /></el-table></template>
      <template v-if="document?.expenses?.length"><h3>关联费用（需先处理后才能反审核）</h3><el-table :data="document.expenses" border><el-table-column prop="id" label="费用记录ID" min-width="230" /><el-table-column prop="expenseName" label="费用类别" /><el-table-column prop="money" label="金额" /><el-table-column prop="data" label="备注" /></el-table></template>
      <template v-if="document?.invoices?.length"><h3>关联发票</h3><el-table :data="document.invoices" border><el-table-column prop="number" label="发票号码" /><el-table-column prop="title" label="发票抬头" /><el-table-column prop="money" label="金额" /></el-table></template>
      <template #actions>
        <div class="settlement-actions">
          <span role="status">{{ nextStep }}</span>
          <el-button v-if="approved && !rereadRequired" type="warning" link :disabled="busy" @click="settle(0)">反审核并撤销本次付款</el-button>
          <el-button v-if="id && !approved && !rereadRequired" type="danger" link :disabled="busy || dirty" @click="remove">删除草稿</el-button>
          <el-button v-if="id" :type="rereadRequired ? 'primary' : 'default'" :link="!rereadRequired" :disabled="busy" @click="reloadDocument">重新读取</el-button>
          <el-button :type="approved && !target && !rereadRequired ? 'primary' : 'default'" :disabled="busy" @click="closeEditor">关闭</el-button>
          <el-button v-if="target" :type="approved && !rereadRequired ? 'primary' : 'default'" :disabled="busy" @click="backToPurchase">返回采购单</el-button>
          <template v-if="!approved && !rereadRequired">
            <el-button v-if="!plan || dirty" :type="!id || dirty ? 'primary' : 'default'" :loading="busy" @click="save">{{ id ? '保存草稿修改' : '保存付款草稿' }}</el-button>
            <el-button v-if="id" :type="dirty || plan ? 'default' : 'primary'" :disabled="busy" @click="previewSettlement">核对结算方案</el-button>
            <el-button v-if="plan && !dirty" type="primary" :disabled="busy" @click="settle(1)">确认付款并核销</el-button>
          </template>
        </div>
      </template>
    </DocumentPanel>
    <PaymentImportDialog v-model="importVisible" @saved="importSaved" />
  </section>
</template>

<script setup lang="ts">
import { generateBillNumber } from '@/utils/billNumber'
import { computed, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter, onBeforeRouteUpdate, onBeforeRouteLeave, type RouteLocationNormalized } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { paymentWorkflow as api, type PaymentDocument, type PaymentPlan, type PaymentAllocation } from '@/apis/finance/paymentWorkflow'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import SettlementRegister from '../SettlementRegister.vue'
import { useSettlementFields } from '../settlementFields'
import PaymentImportDialog from './PaymentImportDialog.vue'

type Line = { id?: string; pid?: string; account: string; money?: number; settle: string; data1: string }
type Option = { id: string; name: string; number: string }
type AllocationRow = PaymentAllocation & { chosen: number }
const route = useRoute(), router = useRouter()
const navigate = useDocumentNavigation()
const workspacePath = route.path
const target = ref<{id:string; number:string}>()
const register = ref<InstanceType<typeof SettlementRegister>>()
const listError = ref('')
const busy = ref(false), editorVisible = ref(false), importVisible = ref(false), error = ref(''), id = ref(''), rereadRequired = ref(false)
const document = shallowRef<PaymentDocument>(), plan = shallowRef<PaymentPlan>(), allocationRows = ref<AllocationRow[]>([])
const form = reactive({ number: '', supplier: '', time: '', data: '', details: [] as Line[] })
const supplierOptions = ref<Option[]>([]), accountOptions = ref<Option[]>([]), supplierLoading = ref(false), accountLoading = ref(false), optionHint = ref('')
const { editor, attempted, errors, invalid, validate } = useSettlementFields(form, () => form.supplier)
const clean = ref('')
let supplierRequest = 0, accountRequest = 0
const snapshot = () => JSON.stringify(form)
const dirty = computed(() => snapshot() !== clean.value)
const approved = computed(() => document.value?.header.examine === 1)
const nextStep = computed(() => {
  if (rereadRequired.value) return '请重新读取最新状态，避免重复付款。'
  if (approved.value) {
    const state = Number(document.value?.header.nucleus)
    const status = state === 2 ? '已核销' : state === 1 ? '部分核销' : '待核销'
    return '付款单已审核，' + status + '。' + (target.value ? '可返回采购单查看。' : '可以关闭。')
  }
  if (invalid.value) return '请补全标红的内容，再保存草稿。'
  if (!id.value) return target.value
    ? '已带入待付金额，可改为部分付款。选择账户后保存草稿。'
    : '选择供应商和账户，填写实际付款金额后保存。退货抵扣稍后核对。'
  if (dirty.value) return '请先保存草稿修改，再核对结算方案。'
  if (!plan.value) return '草稿尚未扣款。点击“核对结算方案”检查原单和金额。'
  if (Math.abs(allocationNet.value - cash.value) > 0.000001) return '请调整核销金额，扣除退货抵扣后应等于实际付款。'
  return '核对账户和原单，点击“确认付款并核销”后才会扣款。'
})
const cash = computed(() => form.details.reduce((sum, line) => sum + Number(line.money || 0), 0))
const allocationNet = computed(() => allocationRows.value.reduce((sum, row) => sum + (row.type === 'buy' ? 1 : -1) * Number(row.chosen || 0), 0))
function blankLine(): Line { return { account: '', settle: '', data1: '' } }
function today() { const now = new Date();return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}` }
async function newDraft() {
  if (busy.value) return
  if (route.query.payment || route.query.purchase) {
    if (await router.replace({ path: route.path, query: {} })) return
  }
  resetDraft()
}
function resetDraft() {
  target.value = undefined
  attempted.value = false
  supplierRequest++;accountRequest++
  supplierLoading.value = accountLoading.value = false
  listError.value = ''
  id.value = '';document.value = undefined;plan.value = undefined;allocationRows.value = [];rereadRequired.value = false;error.value = '';optionHint.value = ''
  Object.assign(form, { number: generateBillNumber('FKD'), time: today(), supplier: '', data: '', details: [blankLine()] });clean.value = snapshot();supplierOptions.value = [];accountOptions.value = [];editorVisible.value = true
}
async function openDocument(identifier: string) {
  if (busy.value) return
  attempted.value = false
  supplierRequest++;accountRequest++
  supplierLoading.value = accountLoading.value = false
  listError.value = '';optionHint.value = ''
  busy.value = true;error.value = '';plan.value = undefined
  try {
    const result = await api.document(identifier);id.value = identifier;document.value = result
    target.value = result.header.purchaseTarget ? {id:result.header.purchaseTarget, number:result.header.purchaseNumber} : undefined
    Object.assign(form, { number: result.header.number, supplier: result.header.supplier, time: result.header.timeText, data: result.header.data || '', details: result.items.map(row => ({ id: row.id, pid: row.pid, account: row.account, money: Number(row.money), settle: row.settle || '', data1: row.data || '' })) })
    supplierOptions.value = [{ id: result.header.supplier, name: result.header.supplierName, number: '' }]
    accountOptions.value = result.items.map(row => ({ id: row.account, name: row.accountName, number: row.accountNumber }))
    clean.value = snapshot();rereadRequired.value = false;editorVisible.value = true
    if(route.query.payment !== identifier) await router.replace({ path: route.path, query: { payment: identifier } })
  } catch (failure) {
    error.value = extractErrorMessage(failure)
    if (id.value !== identifier) editorVisible.value = false
    if (editorVisible.value) rereadRequired.value = true
    else listError.value = error.value
    ElMessage.error(error.value)
  }
  finally { busy.value = false }
}
async function closeEditor() {
  if (busy.value || await navigate.back()) return
  if (dirty.value) {
    try { await ElMessageBox.confirm('有未保存的修改，关闭将放弃这些输入。', '关闭付款单', { type: 'warning' }) }
    catch { return }
  }
  clean.value = snapshot()
  editorVisible.value = false
  if (route.query.payment || route.query.purchase) await router.replace({ path: route.path, query: {} })
}
async function reloadDocument() { if (busy.value || !id.value) return;if (dirty.value) { try { await ElMessageBox.confirm('重新读取将放弃未保存输入，请确认。', '读取最新付款单') } catch { return } } await openDocument(id.value) }
async function searchOptions(kind: 'supplier' | 'account', keyword: string) {
  const current = kind === 'supplier' ? ++supplierRequest : ++accountRequest
  const active = kind === 'supplier' ? supplierLoading : accountLoading;active.value = true
  try { const result = await api.options(kind, keyword, id.value || undefined);if (current !== (kind === 'supplier' ? supplierRequest : accountRequest)) return;const target = kind === 'supplier' ? supplierOptions : accountOptions;target.value = [...result.rows, ...target.value.filter(old => (kind === 'supplier' ? form.supplier === old.id : form.details.some(row => row.account === old.id)) && !result.rows.some(row => row.id === old.id))];optionHint.value = result.hasMore ? '符合条件的选项超过50条，请输入更完整的名称或编号继续搜索。' : '' }
  catch (failure) { if (current === (kind === 'supplier' ? supplierRequest : accountRequest)) error.value = extractErrorMessage(failure) }
  finally { if (current === (kind === 'supplier' ? supplierRequest : accountRequest)) active.value = false }
}
const searchSuppliers = (keyword: string) => searchOptions('supplier', keyword)
const searchAccounts = (keyword: string) => searchOptions('account', keyword)
async function save() {
  if (busy.value || approved.value || rereadRequired.value) return
  error.value = ''
  if (!form.number.trim()) { error.value = '单据编号缺失，请重新开单';return }
  if (!form.details.length) { error.value = '请添加账户明细';return }
  if (!validate()) return
  busy.value = true;error.value = '';plan.value = undefined
  let saved = false
  try { const body = { number: form.number, time: form.time, supplier: form.supplier, data: form.data, ...(id.value ? { version: document.value?.version, details: form.details } : { file: '[]', infoList: form.details }) };const identifier = target.value && !id.value ? await api.save(undefined, body, target.value.id) : await api.save(id.value || undefined, body);id.value = identifier;rereadRequired.value = true;saved = true;clean.value = snapshot();await router.replace({ path: route.path, query: { payment: identifier } });ElMessage.success('付款草稿已保存，尚未扣款') }
  catch (failure) { error.value = extractErrorMessage(failure) }
  finally { busy.value = false }
  if (saved) { await openDocument(id.value);await register.value?.loadList() }
}
function needsSaved() { if (dirty.value) { error.value = '请先保存未提交的修改，再核对或处理付款';return true }return false }
async function previewSettlement() {
  if (busy.value || !id.value || approved.value || rereadRequired.value || needsSaved()) return
  busy.value = true;error.value = '';plan.value = undefined
  try { const result = await api.preview(id.value);if (result.version !== document.value?.version) throw new Error('付款单已变化，请重新读取核对，本次未付款');if (target.value && (result.documents.length !== 1 || result.documents[0].type !== 'buy' || result.documents[0].id !== target.value.id)) throw new Error('核销方案与指定采购单不一致，请重新读取，本次未付款');plan.value = result;allocationRows.value = result.documents.map(row => ({ ...row, chosen: Math.abs(Number(result.allocations.find(line => line.id === row.id && line.type === row.type)?.money || 0)) })) }
  catch (failure) { error.value = extractErrorMessage(failure) }
  finally { busy.value = false }
}
async function settle(target: 0 | 1) {
  if (busy.value || !id.value || !document.value || rereadRequired.value || needsSaved()) return
  if (target && (!plan.value || Math.abs(allocationNet.value - cash.value) > 0.000001)) { error.value = '请核对结算方案，采购核销减退货抵扣必须等于实际付款';return }
  const reviewed = document.value.version, identifier = id.value, input = snapshot(), selected = JSON.stringify(allocationRows.value)
  try { await ElMessageBox.confirm(target ? `将实际支付 ${cash.value} 元，核销 ${allocationRows.value.filter(row => row.chosen > 0).map(row => row.number).join("、")}。请确认账户和原单。` : '将撤销本次付款及原单核销，恢复账户资金和供应商应付。有关联费用、发票等时需先处理。', target ? '确认付款入账' : '确认反审核付款', { type: 'warning' }) } catch { return }
  if (busy.value || id.value !== identifier || document.value?.version !== reviewed || snapshot() !== input || JSON.stringify(allocationRows.value) !== selected) { error.value = '付款内容或结算方案已变化，请重新核对';return }
  busy.value = true;error.value = '';let completed = false
  try { const allocations = target ? JSON.parse(selected).filter((row: AllocationRow) => row.chosen > 0).map((row: AllocationRow) => ({ ...row, money: row.type === 'buy' ? row.chosen : -row.chosen })) : undefined;await api.settle(identifier, target, reviewed, allocations);rereadRequired.value = true;plan.value = undefined;completed = true;ElMessage.success(target ? '实际付款及原单核销已完成' : '本次付款及核销已撤销') }
  catch (failure) { error.value = extractErrorMessage(failure) }
  finally { busy.value = false }
  if (completed) { await openDocument(identifier);await register.value?.loadList() }
}
async function remove() {
  if (busy.value || !id.value || !document.value || rereadRequired.value || needsSaved()) return
  const identifier = id.value, reviewed = document.value.version
  try { await ElMessageBox.confirm('将删除这张未入账付款草稿，保留操作历史。', '删除付款草稿', { type: 'warning' }) } catch { return }
  if (busy.value || id.value !== identifier || document.value?.version !== reviewed || dirty.value) return
  busy.value = true;error.value = ''
  try { await api.remove(identifier, reviewed);editorVisible.value = false;id.value = '';document.value = undefined;busy.value = false;await router.replace({ path: route.path, query: {} });ElMessage.success('付款草稿已删除');await register.value?.loadList() }
  catch (failure) { error.value = extractErrorMessage(failure) }
  finally { busy.value = false }
}
function viewOriginal(row: { type: string; number: string; id: string }) {
  if (busy.value) return
  if (!row.id || !['buy', 'bre'].includes(row.type)) {
    ElMessage.warning('缺少有效的原单关联，请按编号核实。')
    return
  }
  void navigate(row.type === 'buy'
    ? { path: '/purchase-order-report', query: { receipt: row.id, number: row.number } }
    : { path: '/purchase-return-report', query: { draft: row.id } })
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
  if (to.path === route.path && to.query.payment && to.query.payment === id.value) return true
  if (busy.value) return false
  if (editorVisible.value && dirty.value) { try { await ElMessageBox.confirm('页面将切换，有未保存的付款输入。确认放弃这些修改？', '离开付款单', { type: 'warning' }) } catch { return false } }
  return true
}
onBeforeRouteUpdate(allowNavigation)
onBeforeRouteLeave(allowNavigation)
async function fromPurchase(purchase: string) {
  if (busy.value) return
  busy.value = true
  listError.value = ''
  editorVisible.value = false
  let pending: string | undefined
  try {
    const source = await api.purchaseSource(purchase)
    if (route.path !== workspacePath || route.query.purchase !== purchase) return
    pending = source.pending
    if (!pending) {
      resetDraft()
      target.value = { id: source.id, number: source.number }
      form.supplier = source.supplier
      supplierOptions.value = [{id: source.supplier, name: source.supplierName, number: ''}]
      form.details[0].money = Number(source.remaining)
      if (form.time < source.purchaseDate) form.time = source.purchaseDate
      clean.value = snapshot()
    }
  } catch (failure) { listError.value = extractErrorMessage(failure) }
  finally { busy.value = false }
  if (pending) {
    ElMessage.info('本单已有未付款草稿，已为你打开。')
    await openDocument(pending)
  }
}

async function backToPurchase() {
  if (!target.value || busy.value) return
  if (await navigate.back()) return
  await navigate({ path: '/purchase-order-report', query: { receipt: target.value.id, number: target.value.number } })
}
function syncEditor() {
  if (route.path !== workspacePath) { editorVisible.value = false; return }
  const { payment, purchase } = route.query
  if (typeof payment === 'string' && payment) {
    if (payment !== id.value || !editorVisible.value) void openDocument(payment)
  } else if (typeof purchase === 'string' && purchase) {
    void fromPurchase(purchase)
  } else {
    editorVisible.value = false
    plan.value = undefined
  }
}
watch(() => [route.path, route.query.payment, route.query.purchase], syncEditor)
onMounted(syncEditor)
</script>

<style scoped src="../settlement.css"></style>
