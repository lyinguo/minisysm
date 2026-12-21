<template>
  <section class="fulfillment" aria-label="销售订单出库进度">
    <div class="actions">
      <div class="hint" role="status">
        <strong>{{ title }}</strong>
        <span>{{ message }}</span>
      </div>
      <el-button
        v-if="progress && canShip"
        type="primary"
        :disabled="busy"
        @click="copy('sale')"
      >
        {{ progress.hasShipments ? '继续开销售单' : '开销售单' }}
      </el-button>
      <el-button
        v-if="canMove"
        :disabled="busy"
        @click="copy('transfer')"
        >开调拨单</el-button
      >
      <el-button
        v-if="canBuy"
        :disabled="busy"
        @click="copy('purchase')"
        >缺货转采购订单</el-button
      >
      <el-button
        v-if="progress && progress.state === 0 && !progress.hasShipments"
        :disabled="busy"
        @click="emit('reverse')"
        >反审核后修改</el-button
      >
      <el-button :loading="loading" :disabled="busy" @click="load"
        >刷新库存与进度</el-button
      >
    </div>
    <div v-for="item in progress?.pending" :key="item.id" class="shipment allocation">
      <strong>{{ item.name }} · 待配 {{ item.available }} {{ item.unit }}</strong>
      <span>{{ describePlan(item.plan, item.unit) }}</span>
    </div>
    <div v-for="doc in progress?.documents" :key="doc.id" class="shipment">
      <span>销售单 {{ doc.number }}</span>
      <el-tag :type="doc.posted ? 'success' : 'warning'">{{
        doc.posted ? '已出库' : doc.checked ? '已核对' : '草稿'
      }}</el-tag>
      <el-button :type="doc.posted ? 'default' : 'primary'" :disabled="busy" @click="open(doc)">{{
        doc.posted ? '查看出库单' : doc.checked ? '去审核出库' : '去核对销售单'
      }}</el-button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useHttp } from '@/plugins/http'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { describePlan, type StockPlan } from './stockPlan'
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
const emit = defineEmits<{ reverse: []; leave: [] }>()
const router = useRouter()
const progress = ref<Progress>()
const loading = ref(false),
  opening = ref(false),
  error = ref('')
const busy = computed(() => props.disabled || loading.value || opening.value)
const valid = computed(() => progress.value?.pending?.every(line => line.plan && !line.plan.warning))
const canShip = computed(() => valid.value && progress.value?.pending.some(line => line.plan.picks.length))
const canMove = computed(() => valid.value && progress.value?.pending.some(line => line.plan.moves.length))
const canBuy = computed(() => valid.value && progress.value?.pending.some(line => line.plan.shortage > 0))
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
  if (p.availableLines && !valid.value) return '请核对下方配货异常后刷新。'
  if (p.hasShipments && !p.documents.length) return '已有销售单，请联系有销售单查看权限的同事处理。'
  if (p.documents.some((doc) => !doc.posted && !doc.checked))
    return '草稿已占用开单数量。点“去核对销售单”可修改本次发货数量，核对后再审核出库。'
  if (p.documents.some((doc) => !doc.posted))
    return '销售单已核对，点“去审核出库”扣减库存。如需修改，请先在销售单里反核对。'
  if (p.availableLines) return [
    canShip.value ? '开销售单只带入当前可发数量，审核销售单才扣库存。' : '当前没有可直接发出的库存。',
    canMove.value ? '指定仓不足，可先调拨，审核调拨后刷新库存。' : '',
    canBuy.value ? '转采购只带入缺货数量，请核对在途采购，避免重复补货。' : ''
  ].join('')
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
watch(() => props.orderId, load, { immediate: true })
usePageRevisit(load)
async function copy(kind: 'sale' | 'purchase' | 'transfer') {
  if (busy.value) return
  opening.value = true
  try {
    if (await copyApprovedOrder(router, props.orderId, kind)) emit('leave')
    else await load()
  } finally {
    opening.value = false
  }
}
async function open(doc: Shipment) {
  if (busy.value) return
  const failure = await router.push({
    path: '/sales-order-report',
    query: { number: doc.number, sale: doc.id }
  })
  if (!failure) emit('leave')
}
</script>
<style scoped>
.fulfillment {
  padding: 14px 16px;
  border-radius: 8px;
  background: var(--el-color-primary-light-9);
  margin: 0 0 16px;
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
