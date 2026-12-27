<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount, onDeactivated } from 'vue'
import { useRouter } from 'vue-router'
import DashboardGraphic from './DashboardGraphic.vue'
import { checked, useDashboardPanel, type ChartModel } from './dashboardPanel'
import { usePageRevisit } from '@/composables/usePageRevisit'
import {
  getStatistics,
  getFunctions,
  getSummary,
  getOverviewPurchase,
  getOverviewPurchaseReturn,
  getOverviewSale,
  getOverviewSaleReturn,
  getOverviewReceipt,
  getOverviewPayment,
  getOverviewStock,
  getAssets,
  getFunds
} from '@/apis/dashboard/dashboard'
import dayjs from 'dayjs'
import { ElMessage } from 'element-plus'
import PendingWork from './PendingWork.vue'
import PageGuide from '@/components/workspace/PageGuide.vue'
import {
  ArrowRight,
  Coin,
  TrendCharts,
  Tickets,
  Wallet,
  TopRight,
  InfoFilled
} from '@element-plus/icons-vue'
import DocumentShortcuts from '@/components/workspace/DocumentShortcuts.vue'
import { useUserStore } from '@/stores/user'
import { navigationEntries } from '@/utils/workspaceNavigation'

const router = useRouter()
const userStore = useUserStore()
const destinations = computed(() =>
  navigationEntries(
    userStore.menus || [],
    (path) => {
      const resolved = router.resolve(path)
      return resolved.matched.length > 0 && resolved.name !== 'NotFound'
    }
  )
)
const allowed = computed(() => new Set(destinations.value.map(entry => entry.path)))
const availablePath = (path: string) => allowed.value.has(path)
const go = (path: string) => {
  if (availablePath(path)) void router.push(path)
  else ElMessage.info('当前入口不可用，请通过顶部搜索或左侧菜单选择业务页面')
}
/* ========================= 顶部四项统计 ========================= */
type KpiItem = {
  key: string
  label: string
  value: number
  rate: number
  unit?: string
  to: string
}
const metricIcons: Record<string, typeof Coin> = {
  sales: Coin,
  gross: TrendCharts,
  count: Tickets,
  income: Wallet
}
function formatMetric(item: KpiItem) {
  return Number(item.value).toLocaleString('zh-CN', {
    minimumFractionDigits: item.key === 'count' ? 0 : 2,
    maximumFractionDigits: 4
  })
}
const statistics = useDashboardPanel('经营指标加载失败', async () => {
  const data = checked(await getStatistics())
  for (const metric of [data.dailySales, data.dailyGross, data.dailyCount, data.dailyIncome]) {
    if (!numeric(metric?.amount) || !numeric(metric?.rate)) throw new Error('经营指标不完整')
  }
  return [
    {
      key: 'sales',
      label: '销售额',
      value: data.dailySales.amount,
      rate: data.dailySales.rate,
      unit: '元',
      to: '/report/sales/summary'
    },
    {
      key: 'gross',
      label: '销售毛利',
      value: data.dailyGross.amount,
      rate: data.dailyGross.rate,
      unit: '元',
      to: '/report/sales/profit'
    },
    {
      key: 'count',
      label: '销售笔数',
      value: data.dailyCount.amount,
      rate: data.dailyCount.rate,
      unit: '笔',
      to: '/report/sales/detail'
    },
    {
      key: 'income',
      label: '账户入账',
      value: data.dailyIncome.amount,
      rate: data.dailyIncome.rate,
      unit: '元',
      to: '/report/fund/current-account'
    }
  ]
})

function numeric(value: unknown) {
  return (typeof value === 'number' || (typeof value === 'string' && value.trim() !== '')) &&
    Number.isFinite(Number(value))
}

const shortcuts = useDashboardPanel('入口加载失败', async () => {
  const rows = checked(await getFunctions())
  if (!Array.isArray(rows)) throw new Error('常用功能未加载')
  return rows.filter(item => item?.label && availablePath(item.to))
})
const summary = useDashboardPanel('汇总加载失败', async () => {
  const rows = checked(await getSummary())
  if (!Array.isArray(rows) || rows.some(row => !row?.label || !numeric(row.value))) {
    throw new Error('汇总信息不完整')
  }
  return rows
})

const chartTitles = ['采购单', '采购退货单', '销售单', '销售退货单', '收款单', '付款单', '库存数据']
const activeDot = ref(0)
const activeTitle = computed(() => chartTitles[activeDot.value])
const overview = useDashboardPanel<ChartModel>('趋势数据加载失败', async () => {
  const now = dayjs()
  const range = { startDate: now.subtract(29, 'day').format('YYYY-MM-DD'), endDate: now.format('YYYY-MM-DD') }
  const type = activeTitle.value
  if (activeDot.value === 6) {
    const { list } = checked(await getOverviewStock())
    return { kind: 'stock', rows: namedAmounts(list) }
  }
  const fetchers = [
    () => getOverviewPurchase(range),
    () => getOverviewPurchaseReturn({ type, ...range }),
    () => getOverviewSale({ type, ...range }),
    () => getOverviewSaleReturn({ type }),
    () => getOverviewReceipt({ type }),
    () => getOverviewPayment({ type, from: range.startDate, to: range.endDate })
  ]
  const { list } = checked(await fetchers[activeDot.value]())
  if (!Array.isArray(list) || list.some(row => !row?.date || !numeric(row.value))) {
    throw new Error('趋势数据不完整')
  }
  return { kind: 'trend', rows: list, title: type }
})
const dates = computed(() => overview.state.data?.kind === 'trend' ? overview.state.data.rows : [])

function changeTrend(index: number) {
  if (index === activeDot.value || !chartTitles[index]) return
  activeDot.value = index
  void overview.refresh()
}

function namedAmounts(rows: { name: string; value: number }[]) {
  if (!Array.isArray(rows) || rows.some(row => !row?.name || !numeric(row.value))) {
    throw new Error('图表数据不完整')
  }
  return rows
}

const assets = useDashboardPanel('余额加载失败', async () => {
  const { list } = checked(await getAssets())
  if (!Array.isArray(list) || list.some(row => !row?.label || row.value == null)) {
    throw new Error('余额信息不完整')
  }
  return list
})
const funds = useDashboardPanel<ChartModel>('账户余额加载失败', async () => {
  const { list } = checked(await getFunds())
  return { kind: 'funds', rows: namedAmounts(list).slice(0, 5) }
})

// Lower panels are independent of the first screen. Do not request them for a quick task visit.
const balances = ref<HTMLElement>()
let observer: IntersectionObserver | undefined
function stopObserving() {
  observer?.disconnect()
  observer = undefined
}
function refresh() {
  void statistics.refresh()
  void summary.refresh()
  void shortcuts.refresh()
  void overview.refresh()
  function fetchBalances() {
    void assets.refresh()
    void funds.refresh()
  }
  stopObserving()
  if (!balances.value || typeof IntersectionObserver === 'undefined') {
    fetchBalances()
    return
  }
  const current = new IntersectionObserver(entries => {
    if (current !== observer || !entries.some(entry => entry.isIntersecting)) return
    stopObserving()
    fetchBalances()
  }, { rootMargin: '100px' })
  observer = current
  current.observe(balances.value)
}
onMounted(refresh)
usePageRevisit(refresh)
onBeforeUnmount(stopObserving)
onDeactivated(stopObserving)
</script>

<template>
  <div class="home">
    <PageGuide />
    <DocumentShortcuts :entries="destinations" />
    <PendingWork :entries="destinations" />
    <section aria-label="今日经营概览">
      <div class="dashboard-section-heading">
        <h2>今日经营概览</h2>
        <el-tooltip
          trigger="click"
          placement="top"
          content="销售额按已审核销售单含税实际金额统计，不含退货。毛利扣除出库成本，缺少历史凭据时按参考进价估算。账户入账包含转入。昨日对比为今日值除以昨日值。今日为零显示 0%，昨日为零且今日有金额显示 100%。"
        >
          <button class="comparison" type="button">
            <el-icon><InfoFilled /></el-icon>统计口径与昨日对比
          </button>
        </el-tooltip>
      </div>
      <p v-if="statistics.state.error" role="alert">
        {{ statistics.state.error }} <el-button link type="primary" @click="statistics.refresh">重新加载</el-button>
      </p>
      <div v-else v-loading="statistics.state.busy" :aria-busy="statistics.state.busy" class="top-row">
        <button
          v-for="item in statistics.state.data"
          :key="item.key"
          type="button"
          class="kpi-card"
          :disabled="!availablePath(item.to)"
          :title="availablePath(item.to) ? '查看相关报表' : '当前账号没有相关报表入口'"
          @click="go(item.to)"
        >
          <span class="kpi-header">
            <span class="icon-tile"
              ><el-icon><component :is="metricIcons[item.key]" /></el-icon
            ></span>
            {{ item.label }}
            <el-icon v-if="availablePath(item.to)" class="metric-link"><TopRight /></el-icon>
          </span>
          <span class="kpi-body">
            <span class="amount"
              >{{ formatMetric(item) }} <small>{{ item.unit }}</small></span
            >
            <span class="rate">昨日对比 {{ item.rate }}%</span>
          </span>
        </button>
      </div>
    </section>

    <div class="section">
      <div class="panel">
        <div class="panel-title">
          <div>
            <h2>业务趋势</h2>
            <small v-if="dates.length" class="trend-period">
              {{ dates[0].date }} 至 {{ dates[dates.length - 1].date }}
            </small>
          </div>
          <el-select
            :model-value="activeDot"
            aria-label="趋势统计类型"
            class="trend-select"
            @change="changeTrend"
          >
            <el-option v-for="(title, i) in chartTitles" :key="title" :value="i" :label="title" />
          </el-select>
        </div>
        <div v-loading="overview.state.busy" class="chart-panel">
          <div class="chart" role="img" :aria-label="activeTitle + '统计图'">
            <DashboardGraphic v-if="overview.state.data?.rows.length" :model="overview.state.data" />
          </div>
          <el-empty v-if="!overview.state.busy && !overview.state.data?.rows.length"
            :description="overview.state.error || '暂无可用统计数据'" :image-size="64">
            <el-button v-if="overview.state.error" @click="overview.refresh">重新加载</el-button>
          </el-empty>
        </div>
      </div>
      <div class="panel">
        <h2>汇总信息</h2>
        <p v-if="summary.state.error" role="alert">
          {{ summary.state.error }} <el-button link type="primary" @click="summary.refresh">重新加载</el-button>
        </p>
        <div v-else v-loading="summary.state.busy" class="summary">
          <button
            v-for="s in summary.state.data"
            :key="s.label"
            type="button"
            class="summary-item"
            :disabled="!availablePath(s.to)"
            @click="go(s.to)"
          >
            <span>{{ s.label }}</span
            ><strong>{{ s.value }}</strong>
          </button>
        </div>
      </div>
    </div>
    <div v-if="shortcuts.state.data?.length || shortcuts.state.error" class="panel">
      <h2>常用功能</h2>
      <p v-if="shortcuts.state.error" role="alert">
        {{ shortcuts.state.error }} <el-button link type="primary" @click="shortcuts.refresh">重新加载</el-button>
      </p>
      <div v-else class="shortcuts">
        <button
          v-for="s in shortcuts.state.data"
          :key="s.to"
          type="button"
          class="shortcut"
          @click="go(s.to)"
        >
          {{ s.label }}<el-icon><ArrowRight /></el-icon>
        </button>
      </div>
    </div>
    <div ref="balances" class="section bottom">
      <div v-loading="assets.state.busy" class="panel">
        <h2>资金、往来与库存</h2>
        <p v-if="assets.state.error" role="alert">
          {{ assets.state.error }} <el-button link type="primary" @click="assets.refresh">重新加载</el-button>
        </p>
        <el-empty v-else-if="assets.state.data?.length === 0" description="暂无可用余额数据" :image-size="64" />
        <button
          v-for="a in assets.state.data"
          :key="a.label"
          type="button"
          class="asset-item"
          :disabled="!availablePath(a.to)"
          @click="go(a.to)"
        >
          <span>{{ a.label }}</span
          ><strong>{{ a.value }}</strong>
        </button>
      </div>
      <div class="panel">
        <h2>账户余额（最多显示 5 个账户）</h2>
        <div v-loading="funds.state.busy" class="chart-panel">
          <div class="funds-chart" role="img" aria-label="资金统计图">
            <DashboardGraphic v-if="funds.state.data?.rows.length" :model="funds.state.data" />
          </div>
          <el-empty v-if="funds.state.error || funds.state.data?.rows.length === 0"
            :description="funds.state.error || '暂无可用资金数据'" :image-size="64">
            <el-button v-if="funds.state.error" @click="funds.refresh">重新加载</el-button>
          </el-empty>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.home {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-bottom: 8px;
  color: var(--psi-ink);
  font-variant-numeric: tabular-nums;
}
h2 {
  font-size: 17px;
  font-weight: 660;
  line-height: 1.5;
}
.dashboard-section-heading,
.panel-title,
.kpi-body,
.asset-item,
.shortcut {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}
.dashboard-section-heading {
  margin-bottom: 12px;
}
button {
  background: none;
  padding: 0;
  border: 0;
  text-align: left;
  color: inherit;
  font-size: 14px;
}
button:enabled {
  cursor: pointer;
}
.comparison {
  color: var(--psi-muted);
  display: inline-flex;
  gap: 5px;
  align-items: center;
  font-size: 12px;
}
.top-row,
.section {
  display: grid;
  gap: 18px;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.top-row {
  min-height: 110px;
}
.section {
  grid-template-columns: minmax(0, 1.9fr) minmax(340px, 1fr);
}
.bottom {
  grid-template-columns: minmax(320px, 1fr) minmax(0, 1.6fr);
}
.kpi-card,
.panel {
  background: #fff;
  border: 1px solid var(--psi-border);
  border-radius: 14px;
  padding: 20px 22px;
  box-shadow: var(--psi-shadow);
  min-width: 0;
}
.kpi-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  transition:
    box-shadow 0.2s,
    border-color 0.2s;
}
.kpi-card:enabled:hover {
  border-color: #8bc8bf;
  box-shadow: 0 5px 18px #2969560d;
}
.kpi-header {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 550;
  color: #405964;
  width: 100%;
}
.icon-tile {
  height: 34px;
  width: 34px;
  display: grid;
  place-items: center;
  font-size: 19px;
  border-radius: 10px;
  color: #087e72;
  background: #def5ef;
}
.kpi-card:nth-child(2) .icon-tile {
  background: #e8f1ff;
  color: #4176ca;
}
.kpi-card:nth-child(3) .icon-tile {
  background: #f1ebfc;
  color: #7a5dc0;
}
.kpi-card:nth-child(4) .icon-tile {
  background: #fff2dc;
  color: #b8751b;
}
.metric-link {
  margin-left: auto;
  color: #93a6ad;
  font-size: 16px;
}
.kpi-card:hover .metric-link {
  color: var(--psi-accent);
}
.kpi-body {
  flex-wrap: wrap;
  align-items: baseline;
  width: 100%;
  gap: 3px 10px;
}
.amount {
  font-size: clamp(23px, 1.95vw, 32px);
  font-weight: 650;
  line-height: 1.25;
  overflow-wrap: anywhere;
}
.amount small {
  font-size: 13px;
  font-weight: 500;
  color: #526c77;
}
.rate {
  font-size: 12px;
  color: var(--psi-muted);
}
.trend-select {
  width: 142px;
}
.chart-panel {
  position: relative;
}
.trend-period {
  font-size: 12px;
  color: var(--psi-muted);
}
.chart {
  height: 285px;
  margin-top: 6px;
}
.funds-chart {
  height: 260px;
}
.chart-panel > .el-empty {
  position: absolute;
  inset: 0;
}
.shortcuts,
.summary {
  display: grid;
  gap: 10px;
  margin-top: 18px;
}
.shortcuts {
  grid-template-columns: repeat(auto-fit, minmax(min(138px, 100%), 1fr));
}
.shortcut {
  background: #f4f8f8;
  color: #365b63;
  border-radius: 8px;
  padding: 12px 14px;
  font-size: 13px;
}
.shortcut .el-icon {
  color: #94abb1;
}
.summary {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.summary-item {
  color: var(--psi-muted);
  text-align: center;
  padding-block: 8px;
  border-radius: 8px;
  font-size: 13px;
  overflow-wrap: anywhere;
}
.summary-item strong {
  display: block;
  margin-top: 5px;
  font-size: 21px;
  font-weight: 630;
  color: var(--psi-ink);
}
p[role="alert"] {
  color: var(--psi-muted);
  font-size: 13px;
}
.asset-item {
  width: 100%;
  padding: 12px 8px;
  color: #506973;
  border-top: 1px solid #e9eff2;
}
.asset-item strong {
  font-weight: 600;
  color: var(--psi-ink);
}
:is(.asset-item, .shortcut, .summary-item):enabled:hover {
  color: var(--psi-accent);
  background: var(--el-color-primary-light-9);
}
@media (max-width: 1300px) {
  .kpi-card,
  .panel {
    padding: 17px;
  }
  .top-row,
  .section {
    gap: 14px;
  }
}
@media (max-width: 1050px) {
  .top-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .section {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 699px) {
  .home {
    gap: 16px;
  }
  .top-row {
    gap: 10px;
  }
  .kpi-card {
    padding: 13px;
    gap: 10px;
  }
  .kpi-header {
    font-size: 13px;
    gap: 7px;
  }
  .icon-tile {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    font-size: 16px;
  }
  .chart,
  .funds-chart {
    height: 238px;
  }
  .trend-select {
    width: 122px;
  }
  h2 {
    font-size: 16px;
  }
}
</style>
