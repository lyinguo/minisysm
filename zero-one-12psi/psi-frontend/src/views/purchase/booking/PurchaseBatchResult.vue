<template>
  <div v-show="!receiptId && !detailVisible && !receiving" class="result">
    <div class="actions">
      <h3>{{ orders.length === 1 ? '采购订单编号' : '本次采购主编号' }} <span>{{ batchNumber }}</span></h3>
      <el-button link @click="copyNumber">复制编号</el-button>
      <el-button link type="primary" :disabled="busy" @click="refresh">刷新进度</el-button>
    </div>
    <div class="actions summary" role="status">
      <div class="summary-text">
        <strong>{{ status }} · <template v-if="orders.length > 1">{{ orders.length }} 张采购订单 · </template>含税合计 {{ total }} 元</strong>
        <div class="next-step"><span>下一步</span>{{ hint }}</div>
      </div>
      <el-button v-if="drafts.length > 1" type="primary" :disabled="busy"
        @click="runBatch(false)">批量提交审批（{{ drafts.length }} 张）</el-button>
      <el-button v-if="canApprove" type="primary" :disabled="busy" @click="runBatch(true)">{{
        pending.length === 1 ? '审核本单' : '批量审核（' + pending.length + ' 张）'
      }}</el-button>
    </div>
    <el-alert v-if="notice" class="review-throttle" type="warning" :closable="false" :title="notice" show-icon />
    <el-alert v-if="error" type="error" :closable="false" :title="error" show-icon />
    <article v-for="order in items" :key="order.id" class="saved-row">
      <div class="actions">
        <strong>{{ order.supplierName }}</strong>
        <span v-if="items.length > 1" class="order-number">{{ order.number }}</span>
        <el-tag :type="order.stale ? 'info' : order.approved ? 'success' : order.submitted ? 'warning' : 'info'">{{
          order.stale ? '请核对最新状态' : order.approved ? (order.delivery || '已审核') : order.submitted ? '待审核' : '草稿'
        }}</el-tag>
        <span v-if="items.length > 1" class="amount">含税 {{ order.total.toFixed(4) }} 元</span>
        <el-button class="view-order" :link="!order.stale" type="primary" :disabled="busy"
          @click="openDetail({ id: order.id })">查看本单</el-button>
        <template v-if="!order.stale">
          <PurchaseReceiptHandoff v-if="order.approved && !order.closed" :receipt="receipts[order.id]" :disabled="busy"
            @receive="receiving = order.id" @open="receiptId = $event" />
          <OrderSubmission v-else-if="!order.approved" :id="order.id" :number="order.number" :supplier="order.supplierName"
            :version="order.version" :submitted="order.submitted" :disabled="busy"
            :link="order.submitted" :plain="!order.submitted && drafts.length > 1"
            @busy="changing = $event" @changed="value => { clearThrottle(); Object.assign(order, value) }" />
        </template>
      </div>
      <details v-if="order.lines.length">
        <summary>{{ order.stale || order.approved ? '保存时的商品明细' : '商品明细' }}（{{ order.lines.length }} 行）</summary>
        <ul>
          <li v-for="(line, i) in order.lines" :key="i">
            <span>{{ line.product }}</span><span>{{ line.quantity }} {{ line.unit }}</span>
            <span>{{ line.warehouse }}</span><span>{{ line.amount.toFixed(4) }} 元</span>
          </li>
        </ul>
      </details>
    </article>
    <footer class="actions">
      <el-button link :disabled="busy" @click="openDocument('/purchase-booking-report', refresh)">查看全部订单</el-button>
      <el-button link type="primary" :disabled="busy" @click="emit('new-order')">新建下一单</el-button>
    </footer>
  </div>
  <PurchaseReceiveDialog v-if="receiving" visible :order-id="receiving"
    @update:visible="receiving = ''" @created="received" @open-draft="openDraft" />
  <PurchaseBookDetailDialog v-if="detailVisible" v-model:visible="detailVisible"
    :record="currentRow" back-label="返回本次采购" @audit="refresh" @save="refresh" />
  <PurchaseOrderDetailDialog v-if="receiptId" :key="receiptId" visible
    :record="{ id: receiptId }" back-label="返回采购订单" @update:visible="closeReceipt" />
</template>

<script setup lang="ts">
import { useReviewThrottle } from '@/components/trade/useReviewThrottle'
import { computed, defineAsyncComponent, onDeactivated, ref, watch } from 'vue'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { ElMessage, ElMessageBox } from 'element-plus'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'
import type { BatchOrder } from '@/utils/purchaseEntry'
import { usePageRevisit } from '@/composables/usePageRevisit'
import OrderSubmission from './OrderSubmission.vue'
import PurchaseReceiveDialog from './PurchaseReceiveDialog.vue'
import PurchaseReceiptHandoff from './PurchaseReceiptHandoff.vue'

import { usePurchaseOrderDetail } from './usePurchaseOrderDetail'

const { detailVisible, currentRow, loadingDetail, openDetail } = usePurchaseOrderDetail()
const PurchaseBookDetailDialog = defineAsyncComponent(() =>
  import('./PurchaseBookDetailDialog.vue').then(module => module.default)
)
const PurchaseOrderDetailDialog = defineAsyncComponent(() =>
  import('../order/PurchaseOrderDetailDialog.vue').then(module => module.default)
)
const receiptId = ref('')
const receiving = ref('')
onDeactivated(() => { receiptId.value = ''; receiving.value = '' })
function received(document: { id: string; number: string }) {
  if (receiving.value) receipts.value[receiving.value] = document
  receiving.value = ''
}
function openDraft(_number: string, id: string) {
  if (!id) return
  receiptId.value = id
  receiving.value = ''
}

const props = defineProps<{ batchNumber: string; orders: BatchOrder[] }>()
const emit = defineEmits<{ 'new-order': [] }>()
const openDocument = useDocumentNavigation()
const items = ref(props.orders.map(order => ({
  ...order, approved: false, stale: false, delivery: '', closed: false
})))
const { notice, waiting, rejected, reset: clearThrottle } = useReviewThrottle()
const changing = ref(false)
const checking = ref(false)
const busy = computed(() => waiting.value || changing.value || checking.value || loadingDetail.value)
const approved = computed(() => items.value.every(o => o.approved && !o.stale))
const stale = computed(() => items.value.some(o => o.stale))
const pending = computed(() => items.value.filter(o => !o.approved && !o.stale && o.submitted))
const error = ref('')
const drafts = computed(() => items.value.filter(o => !o.submitted && !o.approved && !o.stale))
const canApprove = computed(() => !drafts.value.length && pending.value.length > 0 &&
  pending.value.every(o => o.canAudit === true))
const total = computed(() => items.value.reduce((sum, o) => sum + o.total, 0).toFixed(4))
const status = computed(() => {
  if (stale.value) return '有订单需重新核对'
  if (items.value.every(o => o.closed)) return '本次采购已收货或关闭'
  if (!approved.value && items.value.some(o => o.approved)) return '部分已审核'
  if (approved.value) return '订单已审核'
  if (!drafts.value.length) return '已提交审批'
  return drafts.value.length === items.value.length ? '已保存草稿' : '部分已送审'
})
const receipts = ref<Record<string, { id: string; number: string } | undefined>>({})
const hint = computed(() => {
  if (stale.value) return '状态有变化的订单请点“查看本单”核实，其他订单可照常处理。'
  if (items.value.every(o => o.closed)) return '点“查看本单”查询收货记录和付款情况。'
  if (!approved.value && items.value.some(o => o.approved)) return '请按各供应商的状态处理，已审核的订单可单独收货。'
  if (approved.value) {
    if (Object.keys(receipts.value).length) return '点“打开采购单”核对实收数量，审核采购单后才入库。'
    return '到货后点“收货及入库进度”，按实收数量生成采购单，可分批收货。'
  }
  if (drafts.value.length > 1) return '核对明细后批量提交审批，也可按供应商单独提交。'
  if (drafts.value.length) return '核对商品、数量和仓库后提交审批。'
  return canApprove.value ? '核对明细后审核订单。审核订单不会入库或付款。'
    : '等待审核人处理。审核通过后点“查看本单”收货。'
})

async function copyNumber() {
  try {
    await navigator.clipboard.writeText(props.batchNumber)
    ElMessage.success('编号已复制')
  } catch {
    ElMessage.info('请选中编号后手动复制')
  }
}

async function runBatch(audit: boolean) {
  if (busy.value || (audit && !canApprove.value)) return
  const selected = audit ? pending.value : drafts.value
  if (!selected.length) return
  const command = selected.map(({ id, version }) => ({ id, version }))
  changing.value = true
  clearThrottle()
  error.value = ''
  try {
    const action = audit ? '审核' : '提交审批'
    const amount = selected.reduce((sum, o) => sum + o.total, 0).toFixed(4)
    await ElMessageBox.confirm(
      (selected.length === 1 ? selected[0].supplierName + ' · ' + selected[0].number : '采购编号 ' + props.batchNumber) +
      '，共 ' + command.length + ' 张订单，含税 ' + amount +
      ' 元。' + (audit ? '通过后可按实际到货数量收货，不会直接入库或付款。' : '提交后进入待审核列表。'),
      '确认' + action, { confirmButtonText: '确认' + action, cancelButtonText: '返回核对' }
    )
    if (audit) {
      const ids = command.map(o => o.id)
      const versions = Object.fromEntries(command.map(o => [o.id, o.version]))
      const result = await PurchaseOrderAPI.auditPurchaseOrders(ids, 1, versions)
      const accepted = result.data
      if (result.code !== 10000 || accepted?.length !== ids.length ||
        !ids.every(id => accepted.includes(id))) throw new Error(result.message || '请查询订单确认审核结果')
      selected.forEach(o => { o.approved = true })
    } else {
      const result = await PurchaseOrderAPI.submitBatch(command)
      const submitted = result.data
      if (result.code !== 10000 || !submitted || !selected.every(o => submitted[o.id]?.submitted && submitted[o.id].version))
        throw new Error(result.message || '请查询订单确认提交结果')
      selected.forEach(order => Object.assign(order, submitted[order.id]))
    }
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') {
      const step = audit ? (command.length === 1 ? '审核本单' : '批量审核') : '批量提交审批'
      if (rejected(e, step)) return
      error.value = e instanceof Error ? e.message : '操作未确认，请查看最新订单状态'
      await refresh()
    }
  } finally {
    changing.value = false
  }
}

function closeReceipt() {
  receiptId.value = ''
  void refresh()
}
watch(detailVisible, (open, previous) => {
  if (previous && !open) void refresh()
})
let sequence = 0
// Never attach a fresh version to the old preview after an edit in another page.
async function refresh() {
  clearThrottle()
  const request = ++sequence
  checking.value = true
  try {
    const result = await PurchaseOrderAPI.getPurchaseOrderList({number:props.batchNumber, pageIndex:1, pageSize:200})
    const current = new Map(result.data?.rows?.map(row => [String(row.id),row]))
    if (request !== sequence) return
    for (const order of items.value) {
      const row = current.get(order.id)
      order.stale = true
      if (result.code !== 10000 || !row || row.number !== order.number) continue
      if (row.examineName === '已审核') {
        order.approved = true
        order.closed = ['2','3'].includes(String(row.state))
        order.delivery = ({'0':'待收货', '1':'部分收货', '2':'已全部入库', '3':'已关闭'} as Record<string,string>)[String(row.state)] || '已审核'
        order.stale = false
      } else if (!order.approved && row.version && row.version === order.version &&
          (row.examineName === '未审核' || row.examineName === '待审核')) {
        order.submitted = row.examineName === '待审核'
        order.stale = false
      }
    }
  } catch {
    if (request === sequence) items.value.forEach(o => { o.stale = true })
  } finally {
    if (request === sequence) checking.value = false
  }
}
usePageRevisit(refresh)
</script>

<style scoped>
.result { overflow-wrap: anywhere; line-height: 1.6; }
.actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 14px; }
.actions .el-button { margin: 0; }
h3 { margin: 0 auto 0 0; font-size: 16px; }
h3 span, .order-number { color: var(--el-color-primary); user-select: all; font-variant-numeric: tabular-nums; }
.summary { background: var(--el-color-primary-light-9); border-radius: 10px; margin: 12px 0 0; padding: 12px 16px; }
.summary-text { flex: 1 1 320px; font-size: 13px; }
.next-step { margin-top: 4px; }
.next-step span { margin-right: 8px; font-weight: 600; color: var(--el-color-primary-dark-2); }
strong { color: var(--el-text-color-primary); font-size: 15px; }
.actions .view-order { margin-left: auto; }
.saved-row { padding: 12px 0; border-bottom: 1px solid var(--psi-border); }
summary { width: fit-content; margin-top: 4px; cursor: pointer; color: var(--el-color-primary); font-size: 13px; }
footer { justify-content: flex-end; padding-top: 12px; }
ul { list-style: none; padding: 0; margin: 8px 0 0; }
li { display: grid; grid-template-columns: 2fr 1fr 1.3fr 1fr; gap: 6px 12px; padding: 10px 14px; border-bottom: 1px solid var(--el-border-color-lighter); }
li:nth-child(odd) { background: var(--el-fill-color-lighter); }
li span:last-child { text-align: right; font-variant-numeric: tabular-nums; }
@container (max-width: 630px) {
  h3 span { display: block; font-size: 14px; }
  .order-number { flex-basis: 100%; }
  .actions .view-order { margin-left: 0; }
  li { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  li span:nth-child(even) { text-align: right; }
}
</style>
