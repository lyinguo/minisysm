<template>
  <section class="fulfillment" aria-label="销售订单出库进度">
    <div class="actions">
      <div class="hint" role="status">
        <strong>{{ title }}</strong>
        <span><b v-if="nextDocument || nextAction">下一步</b>{{ message }}</span>
      </div>
      <el-button
        v-if="progress && canShip"
        :type="nextAction === 'sale' ? 'primary' : 'default'"
        :disabled="busy"
        @click="copy('sale')"
      >
        {{ progress.hasShipments ? '继续开销售单' : '开销售单' }}
      </el-button>
      <el-button
        v-if="canMove"
        :type="nextAction === 'transfer' ? 'primary' : 'default'"
        :disabled="busy"
        @click="copy('transfer')"
        >开调拨单</el-button
      >
      <el-button
        v-if="canBuy"
        :type="nextAction === 'purchase' ? 'primary' : 'default'"
        :disabled="busy"
        @click="copy('purchase')"
        >缺货转采购订单</el-button
      >
      <el-button
        v-if="progress && progress.state === 0 && !progress.hasShipments"
        link
        :disabled="busy"
        @click="emit('reverse')"
        >反审核后修改</el-button
      >
      <el-button :link="!!progress" type="primary" :loading="loading" :disabled="busy" @click="load"
        >刷新库存与进度</el-button
      >
    </div>
    <div v-for="doc in documents" :key="doc.id" class="shipment">
      <span>销售单 {{ doc.number }}</span>
      <el-tag :type="doc.posted ? 'success' : 'warning'">{{
        doc.posted ? '已出库' : doc.checked ? '已核对' : '草稿'
      }}</el-tag>
      <el-button :type="nextDocument === doc ? 'primary' : 'default'" :disabled="busy" @click="open(doc)">{{
        doc.posted ? '查看出库单' : doc.checked ? '去审核出库' : '去核对销售单'
      }}</el-button>
    </div>
    <div v-for="item in progress?.pending" :key="item.id" class="shipment allocation">
      <strong>{{ item.name }} · 待配 {{ item.available }} {{ item.unit }}</strong>
      <span v-if="item.plan.warning || item.plan.service">{{ describePlan(item.plan, item.unit) }}</span>
      <div v-else class="distribution">
        <span v-if="!item.plan.picks.length && !item.plan.moves.length">{{ stockReason(item.plan) }}</span>
        <span v-for="pick in item.plan.picks" :key="pick.warehouse">{{ pick.name }}可发 {{ pick.nums }} {{ item.unit }}</span>
        <span v-for="move in item.plan.moves" :key="'move-'+move.warehouse">从{{ move.name }}调入 {{ move.nums }} {{ item.unit }}</span>
        <b v-if="item.plan.shortage">还缺 {{ item.plan.shortage }} {{ item.unit }}</b>
        <small v-if="item.plan.batch || item.plan.serial">出库时请核对{{ item.plan.batch ? '批次' : '' }}{{ item.plan.serial ? '序列号' : '' }}</small>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onDeactivated, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { useHttp } from '@/plugins/http'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { describePlan, stockReason, type StockPlan } from './stockPlan'
import { copyApprovedOrder } from '../orderCopy'

type Shipment = { id: string; number: string; posted: number; checked: number }
type Progress = {
  state: number
  availableLines: number
  pending: Array<{id:string; name:string; available:number; unit:string; plan:StockPlan}>
  hasShipments: boolean
  documents: Shipment[]
}
const props = defineProps<{ orderId: string; disabled: boolean }>()
const emit = defineEmits<{ reverse: []; leave: []; resume: [] }>()
const router = useRouter()
const openDocument = useDocumentNavigation()
const progress = ref<Progress>()
const loading = ref(false),
  opening = ref(false),
  error = ref('')
const busy = computed(() => props.disabled || loading.value || opening.value)
const valid = computed(() => progress.value?.pending?.every(line => line.plan && !line.plan.warning))
const canShip = computed(() => valid.value && progress.value?.pending.some(line => line.plan.picks.length))
const canMove = computed(() => valid.value && progress.value?.pending.some(line => line.plan.moves.length))
const canBuy = computed(() => valid.value && progress.value?.pending.some(line => line.plan.shortage > 0))
// 先处理已经占用开单数量的销售单，再提示可发、调拨或补货。
const documents = computed(() => {
  const docs = progress.value?.documents ?? []
  return [
    ...docs.filter(doc => !doc.posted && !doc.checked),
    ...docs.filter(doc => !doc.posted && doc.checked),
    ...docs.filter(doc => doc.posted)
  ]
})
const nextDocument = computed(() => documents.value.find(doc => !doc.posted))
const nextAction = computed(() => {
  if (nextDocument.value || (progress.value?.hasShipments && !documents.value.length)) return
  if (canShip.value) return 'sale'
  if (canMove.value) return 'transfer'
  if (canBuy.value) return 'purchase'
})
const title = computed(() => {
  const p = progress.value
  if (!p) return loading.value ? '正在查询出库进度' : '无法读取出库进度'
  return (
    ['已审核 · 未出库', '已审核 · 部分出库', '已全部出库', '订单已关闭'][p.state] ||
    '请核对订单状态'
  )
})
const message = computed(() => {
  const p = progress.value
  if (!p) return error.value
  if (p.hasShipments && !p.documents.length) return '已有销售单，请联系有销售单查看权限的同事处理。'
  if (nextDocument.value)
    return nextDocument.value.checked
      ? '销售单已核对，审核出库后扣减库存。需要修改时先反核对。'
      : '草稿已占用开单数量，请先核对销售单的发货数量。'
  if (p.availableLines && !valid.value) return '请核对下方配货异常后刷新。'
  if (p.availableLines) return [
    canShip.value ? '按可发数量开销售单，审核销售单后扣库存。' : '',
    canMove.value ? '指定仓不足，可先调拨，审核调拨后刷新库存。' : '',
    canBuy.value ? '缺货转采购前请核对在途采购，避免重复补货。' : ''
  ].join('') || '暂无可直接发出的库存。'
  return p.state === 2 ? '已完成出库，可查看下方关联销售单。' : '当前没有可开单数量。'
})
let request = 0
async function load() {
  const seq = ++request
  loading.value = true
  error.value = ''
  progress.value = undefined
  try {
    const result = await useHttp().get<Progress>('/sale/order/shipments', { id: props.orderId })
    if (seq !== request) return
    if (result.code !== 10000 || !Array.isArray(result.data?.documents))
      throw new Error(result.message || '请刷新重试')
    progress.value = result.data
  } catch (e) {
    if (seq === request) error.value = e instanceof Error ? e.message : '请刷新重试'
  } finally {
    if (seq === request) loading.value = false
  }
}
let action = 0
function invalidate() {
  request++
  action++
  opening.value = false
}
watch(() => props.orderId, () => {
  invalidate()
  void load()
}, { immediate: true })
onDeactivated(invalidate)
onBeforeUnmount(invalidate)
usePageRevisit(load)
function resumeOrder(seq: number) {
  if (seq !== action) return
  emit('resume')
  return load()
}
async function copy(kind: 'sale' | 'purchase' | 'transfer') {
  if (busy.value) return
  const seq = ++action
  const id = props.orderId
  const source = router.currentRoute.value
  const current = () => seq === action && id === props.orderId && !props.disabled
  opening.value = true
  try {
    const moved = openDocument.inPlace
      ? await copyApprovedOrder(router, id, kind, current, path => openDocument(path, () => resumeOrder(seq)))
      : await copyApprovedOrder(router, id, kind, current)
    if (!current()) return
    if (moved && !openDocument.inPlace) emit('leave')
    else if (!moved && router.currentRoute.value === source) await load()
  } finally {
    if (seq === action) opening.value = false
  }
}
async function open(doc: Shipment) {
  if (busy.value) return
  const seq = ++action
  opening.value = true
  try {
    const failure = await openDocument({
      path: '/sales-order-report',
      query: { number: doc.number, sale: doc.id }
    }, () => resumeOrder(seq))
    if (seq === action && !failure && !openDocument.inPlace) emit('leave')
  } catch (error) {
    if (seq === action) ElMessage.error(error instanceof Error ? error.message : '销售单打开失败，请重试')
  } finally {
    if (seq === action) opening.value = false
  }
}
</script>
<style scoped>
.distribution { display:flex; flex-wrap:wrap; gap:6px 12px; align-items:center; }
.distribution span { color:var(--el-color-primary); }
.distribution b { color:var(--el-color-danger); }
.fulfillment {
  padding: 12px 16px;
  border-radius: 8px;
  background: var(--el-color-primary-light-9);
  margin: 0 0 12px;
}
.actions,
.shipment {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.hint {
  display: grid;
  gap: 4px;
  flex: 1 1 260px;
  color: var(--el-text-color-regular);
  font-size: 13px;
  line-height: 1.5;
}
.hint strong {
  font-size: 15px;
  color: var(--el-text-color-primary);
}
.hint b {
  margin-right: 8px;
  color: var(--el-color-primary-dark-2);
  font-weight: 600;
}
.shipment {
  border-top: 1px solid var(--el-border-color);
  padding-top: 10px;
  margin-top: 10px;
  overflow-wrap: anywhere;
}
.shipment span:first-child {
  margin-right: auto;
}
.fulfillment .el-button {
  margin-left: 0;
}
</style>
