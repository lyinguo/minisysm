<template>
  <section class="fulfillment" aria-label="销售订单出库进度">
    <div class="actions">
      <div class="hint" role="status">
        <strong>{{ title }}</strong>
        <span>{{ message }}</span>
      </div>
      <el-button
        v-if="progress?.availableLines"
        type="primary"
        :disabled="busy"
        @click="copy('sale')"
      >
        {{ progress.hasShipments ? '继续开销售单' : '开销售单' }}
      </el-button>
      <el-button
        v-if="progress && [0, 1].includes(progress.state)"
        :disabled="busy"
        @click="copy('purchase')"
        >转采购订单</el-button
      >
      <el-button
        v-if="progress && progress.state === 0 && !progress.hasShipments"
        :disabled="busy"
        @click="emit('reverse')"
        >反审核后修改</el-button
      >
      <el-button v-if="error || progress?.hasShipments" :loading="loading" @click="load"
        >刷新进度</el-button
      >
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
import { copyApprovedOrder } from '../orderCopy'

type Shipment = { id: string; number: string; posted: number; checked: number }
type Progress = {
  state: number
  availableLines: number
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
  if (p.documents.some((doc) => !doc.posted && !doc.checked))
    return '草稿已占用开单数量。点“去核对销售单”可修改本次发货数量，核对后再审核出库。'
  if (p.documents.some((doc) => !doc.posted))
    return '销售单已核对，点“去审核出库”扣减库存。如需修改，请先在销售单里反核对。'
  if (p.availableLines) return '开销售单办理出库。缺货时可转采购订单，另选供货商。'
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
async function copy(kind: 'sale' | 'purchase') {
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
