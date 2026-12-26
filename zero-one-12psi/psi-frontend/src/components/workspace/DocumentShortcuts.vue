<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, ShoppingCart, Sell, Box, Wallet, CreditCard, Grid } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import GettingStarted from './GettingStarted.vue'
import { documentTask } from '@/utils/documentTasks'
import { actionsFor, areas, type Area } from '@/utils/workspaceActions'
import type { NavigationEntry } from '@/utils/workspaceNavigation'

const props = defineProps<{ entries: NavigationEntry[] }>()
const router = useRouter()
const paths = computed(() => new Set(props.entries.map(entry => entry.path)))
const choices = {
  purchase: [
    { path: '/purchase-booking', title: '货还没到，先下单', hint: '建采购订单，记录商品和预计到货日期。' },
    { path: '/purchase-booking-report', title: '有订单，按单收货', hint: '找到原订单，只填这次实际到货的数量。' },
    { path: '/purchase-order', title: '没有订单，直接收货', hint: '开采购单，核对并审核后库存增加。' }
  ],
  sales: [
    { path: '/sales-booking', title: '客户先订货，稍后发货', hint: '建销售订单，记录客户和商品，暂不扣库存。' },
    { path: '/sales-booking-report', title: '有订单，按单发货', hint: '找到客户的原订单，按可发数量开销售单。' },
    { path: '/sales-order', title: '没有订单，直接卖货', hint: '开销售单，核对并审核后库存减少。' }
  ]
}
type Trade = keyof typeof choices
const trade = ref<Trade>()
const scenarios = computed(() => trade.value
  ? choices[trade.value].filter(item => paths.value.has(item.path)) : [])
const primary = computed(() => [
  { key: 'purchase', label: '我要进货', icon: ShoppingCart },
  { key: 'sales', label: '我要卖货', icon: Sell },
  { key: '/inventory-query', label: '查询库存', icon: Box },
  { key: '/receipt-order', label: '登记收款', icon: Wallet },
  { key: '/payment-order', label: '登记付款', icon: CreditCard }
].filter(({ key }) => key === 'purchase' || key === 'sales'
  ? choices[key].some(item => paths.value.has(item.path)) : paths.value.has(key)))
const expanded = ref(false)
function choose(key: string) {
  expanded.value = false
  if (key === 'purchase' || key === 'sales') {
    trade.value = key === trade.value ? undefined : key
  } else {
    trade.value = undefined
    void router.push(key)
  }
}
// 同一地址只保留一个入口。优先保留常驻按钮，其次把原单处理合并到查单入口。
const catalog = computed(() => {
  const daily = new Set(primary.value.map(item => item.key))
  const actions = new Map(actionsFor(paths.value).map(item => [item.path, item]))
  const registers = []
  for (const path of paths.value) {
    const task = documentTask(path)
    if (!task) continue
    const action = actions.get(path)
    registers.push({
      ...task, path,
      label: action?.title || task.purpose,
      hint: action?.hint || task.purpose
    })
    actions.delete(path)
  }
  return { actions: [...actions.values()].filter(item => !daily.has(item.path)), registers }
})
const groups = computed(() => areas.filter(area =>
  catalog.value.actions.some(item => item.area === area) ||
  catalog.value.registers.some(item => item.group === area)))
const chosen = ref<Area>()
const active = computed(() => groups.value.find(group => group === chosen.value) || groups.value[0])
const current = computed(() => catalog.value.actions.filter(item => item.area === active.value))
const registers = computed(() => catalog.value.registers.filter(item => item.group === active.value))
</script>

<template>
  <section v-if="primary.length || groups.length" class="document-shortcuts" aria-label="办理业务">
    <div v-if="primary.length" class="daily">
      <button v-for="entry in primary" :key="entry.key" type="button"
        :aria-expanded="entry.key.startsWith('/') ? undefined : trade === entry.key"
        @click="choose(entry.key)">
        <el-icon><component :is="entry.icon" /></el-icon>{{ entry.label }}
      </button>
      <button v-if="groups.length" type="button" :aria-expanded="expanded" aria-controls="business-catalog"
        @click="trade = undefined; expanded = !expanded">
        <el-icon><Grid /></el-icon>{{ expanded ? '收起业务' : '更多业务' }}
      </button>
    </div>
    <section v-if="trade && scenarios.length" :key="trade" class="scenarios" aria-live="polite">
      <header><h2>{{ trade === 'purchase' ? '这批货到哪一步了？' : '客户现在要提货吗？' }}</h2></header>
      <div class="start-actions">
        <button v-for="item in scenarios" :key="item.path" type="button" @click="router.push(item.path)">
          <strong>{{ item.title }}<el-icon><ArrowRight /></el-icon></strong>
          <span>{{ item.hint }}</span>
        </button>
      </div>
      <details>
        <summary>第一次开单，先准备哪些资料？</summary>
        <GettingStarted :trade="trade" />
      </details>
    </section>
    <div v-if="groups.length && (expanded || !primary.length)" id="business-catalog">
      <header>
        <h2>按业务查找</h2>
        <div v-if="groups.length > 1" role="group" aria-label="选择业务">
          <button v-for="group in groups" :key="group" type="button" :aria-pressed="group === active"
            @click="chosen = group">{{ group }}</button>
        </div>
      </header>
      <div v-if="current.length" class="start-actions">
        <button v-for="item in current" :key="item.path" type="button" @click="router.push(item.path)">
          <strong>{{ item.title }}<el-icon><ArrowRight /></el-icon></strong>
          <span>{{ item.hint }}</span>
        </button>
      </div>
      <div v-if="registers.length" class="shortcuts">
        <b>继续处理已有单据</b>
        <button v-for="item in registers" :key="item.path" type="button" :title="item.hint"
          @click="router.push(item.path)">{{ item.name }} · {{ item.label }}</button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.document-shortcuts {
  container-type: inline-size;
  padding: 8px;
  background: var(--el-bg-color);
  border: 1px solid var(--psi-border);
  border-radius: 14px;
  box-shadow: var(--psi-shadow);
}
.daily { display: flex; flex-wrap: wrap; gap: 4px; }
.daily button {
  flex: 1 1 108px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 12px 4px;
  border-radius: 8px;
  font-weight: 600;
}
.daily button:not([aria-controls]) { background: #f2f8f8; }
.daily button:is(:hover, :focus-visible, [aria-expanded=true]) { background: #def1ed; color: #095f58; }
.daily .el-icon { font-size: 19px; }
#business-catalog, .scenarios { padding: 12px; }
.scenarios { padding-bottom: 4px; }
.scenarios header { margin: 2px 0 10px; }
.scenarios h2 { font-size: 16px; }
summary { cursor: pointer; color: #086d67; padding: 12px 0 4px; font-size: 13px; }
.daily button[aria-expanded=true] { box-shadow: inset 0 -2px var(--psi-accent); }
@container(max-width: 735px) {
  .daily { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); }
  .daily button { flex-direction: column; gap: 5px; font-size: 13px; padding: 9px 1px; }
}
@container(max-width: 245px) {
  .daily { grid-template-columns: repeat(2,minmax(0,1fr)); }
}
header, header div, .shortcuts, strong { display: flex; gap: 8px; align-items: center; }
header, strong { justify-content: space-between; }
header { flex-wrap: wrap; margin-bottom: 14px; }
h2 { margin: 0; font-size: 18px; font-weight: 650; }
.el-icon { color: var(--psi-accent); }
button { font-size: 14px; color: var(--psi-ink); background: transparent; border: 0; cursor: pointer; }
header div { gap: 3px; padding: 3px; background: #f1f5f7; border-radius: 9px; }
header button { padding: 7px 15px; border-radius: 7px; }
header button[aria-pressed=true] { background: var(--psi-accent); color: white; font-weight: 600; }
.start-actions { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,172px),1fr)); gap: 10px; }
.start-actions button {
  text-align: left; padding: 14px; border: 1px solid var(--psi-border); border-radius: 10px;
  display: flex; flex-direction: column; gap: 6px;
}
.start-actions button:is(:focus-visible,:hover) { border-color: var(--psi-accent); background: #effbf8; }
strong { width: 100%; font-size: 15px; }
.start-actions span { font-size: 13px; line-height: 1.6; color: #51667a; }
.shortcuts { flex-wrap: wrap; margin-top: 14px; gap: 6px 12px; font-size: 13px; }
.shortcuts b { font-weight: 500; color: #52667a; }
.shortcuts button { color: #086d67; background: #edf7f6; padding: 6px 10px; border-radius: 6px; }
.shortcuts button:hover { text-decoration: underline; }
@container(max-width: 660px) {
  .scenarios .start-actions { grid-template-columns: 1fr; }
  header div { width: 100%; }
  header button { flex: 1; padding: 8px 0; font-size: 13px; }
  .start-actions { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .start-actions button { padding: 10px; }
  .start-actions button:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .shortcuts { gap: 6px; }
  .shortcuts b { width: 100%; }
}
@container(max-width: 370px) {
  .start-actions { grid-template-columns: 1fr; gap: 6px; }
  .start-actions button { padding: 8px 10px; gap: 2px; }
  header div { display: grid; grid-template-columns: repeat(3,1fr); }
}
</style>
