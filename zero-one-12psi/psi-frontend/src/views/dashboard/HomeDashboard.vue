<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import type { EChartsOption } from 'echarts'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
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
import { workspaceSettings } from '@/composables/useBusinessSettings'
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
import GettingStarted from '@/components/workspace/GettingStarted.vue'
import { useUserStore } from '@/stores/user'
import { navigationEntries } from '@/utils/workspaceNavigation'

type FundItem = { name: string; value: number }

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer
])

const router = useRouter()
const userStore = useUserStore()
const destinations = computed(() =>
  navigationEntries(
    userStore.menus || [],
    (path) => router.resolve(path).matched.length > 0 && router.resolve(path).name !== 'NotFound'
  )
)
const availablePath = (path: string) => destinations.value.some((entry) => entry.path === path)
const go = (path: string) => {
  if (availablePath(path)) void router.push(path)
  else ElMessage.info('当前入口不可用，请通过顶部搜索或左侧菜单选择业务页面')
}
const dashboardLoading = ref(true)
const failedSections = ref(0)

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
const kpis = ref<KpiItem[]>([])

/* ========================= 常用功能 + 汇总信息 ========================= */
const shortcuts = ref<{ label: string; to: string }[]>([])
const summary = ref<{ label: string; value: number; to: string }[]>([])

/* ========================= 数据概览 ========================= */
const overviewRef = ref<HTMLDivElement | null>(null)
let overviewChart: echarts.ECharts | null = null

const chartTitles = ['采购单', '采购退货单', '销售单', '销售退货单', '收款单', '付款单', '库存数据']
const trendLoading = ref(false)
const trendError = ref('')
const activeDot = ref(0)
const activeTitle = computed(() => chartTitles[activeDot.value])
const overviewData = ref<{ date: string; value: number }[]>([])
const stockData = ref<{ name: string; value: number }[]>([])

/* ========================= 资产数据 & 资金数据 ========================= */
const assets = ref<{ label: string; value: string; to: string }[]>([])
const totalAsset = computed(() =>
  assets.value.reduce((sum, item) => {
    const num = parseFloat(item.value.replace(/[^\d.-]/g, ''))
    return sum + (isNaN(num) ? 0 : num)
  }, 0)
)

const fundsRef = ref<HTMLDivElement | null>(null)
let fundsChart: echarts.ECharts | null = null
const fundsData = ref<FundItem[]>([])
const COLOR_NEG = '#d58c47'
const COLOR_POS = '#139888'

/* ========================= 数据获取 ========================= */

// 顶部四项
async function fetchStatistics() {
  const { data } = await getStatistics()
  if (!data) return
  kpis.value = [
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
      label: '资金收入',
      value: data.dailyIncome.amount,
      rate: data.dailyIncome.rate,
      unit: '元',
      to: '/receipt-order-report'
    }
  ]
}

// 常用功能
async function fetchShortcuts() {
  const { data } = await getFunctions()
  if (!data) return
  shortcuts.value = Array.isArray(data) ? data.filter((item) => availablePath(item.to)) : []
}

// 汇总信息
async function fetchSummary() {
  const { data } = await getSummary()
  if (!data) return
  summary.value = data
}

// 数据概览
const today = dayjs().format('YYYY-MM-DD')
const thirtyDaysAgo = dayjs().subtract(29, 'day').format('YYYY-MM-DD')
const defaultRange = { startDate: thirtyDaysAgo, endDate: today } //采购单
const purchaseReturnParams = {
  type: '采购退货单', // 采购退货单
  startDate: thirtyDaysAgo, // 复用已有的日期
  endDate: today
}
const saleParams = {
  type: '销售单', //销售单
  startDate: thirtyDaysAgo,
  endDate: today
}
const saleReturnParams = { type: '销售退货单' } //销售退货单
const receiptParams = { type: '收款单' } // 收款单
const defaultPaymentParams = { type: '付款单', from: thirtyDaysAgo, to: today }

let overviewVersion = 0
async function fetchOverviewData(i = activeDot.value) {
  const version = ++overviewVersion
  const overviewFetchers = [
    () => getOverviewPurchase(defaultRange),
    () => getOverviewPurchaseReturn(purchaseReturnParams),
    () => getOverviewSale(saleParams),
    () => getOverviewSaleReturn(saleReturnParams),
    () => getOverviewReceipt(receiptParams),
    () => getOverviewPayment(defaultPaymentParams),
    getOverviewStock
    // () => getOverviewStock(defaultRange),
  ]

  const fetcher = overviewFetchers[i]
  let data
  try {
    data = (await fetcher()).data
  } catch (err) {
    if (version !== overviewVersion) return
    trendError.value = '趋势数据加载失败'
    throw err
  }
  if (version !== overviewVersion) return
  if (!data?.list?.length) {
    overviewChart?.clear()
    if (i < 6) overviewData.value = []
    else stockData.value = []
    return
  }
  if (i < 6) {
    // 折线图：date-value 对应
    overviewData.value = data.list as { date: string; value: number }[]
  } else {
    // 饼图：name-value 对应
    stockData.value = data.list as { name: string; value: number }[]
  }

  drawOverview()
}

// 资产数据
async function fetchAssets() {
  const { data } = await getAssets()
  if (!data) return
  assets.value = data.list
}

// 资金数据
async function fetchFundsData() {
  const { data } = await getFunds()
  if (!data) return
  fundsData.value = (data.list || []).slice(0, 5)
  drawFunds()
}

/* ========================= 图表渲染 ========================= */
function drawOverview() {
  if (!overviewRef.value) return
  if (!overviewChart) overviewChart = echarts.init(overviewRef.value)

  if (activeDot.value < 6) {
    const option: EChartsOption = {
      tooltip: { trigger: 'axis', confine: true },
      grid: { top: 26, left: 8, right: 22, bottom: 10, containLabel: true },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: overviewData.value.map((d) => d.date),
        axisTick: { show: false },
        axisLine: { lineStyle: { color: '#e0eaed' } },
        axisLabel: {
          margin: 15,
          color: '#708792',
          hideOverlap: true,
          formatter: (value) => value.replace(/^\d{4}-/, '')
        }
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: '#708792' },
        splitLine: { lineStyle: { type: 'dashed', color: '#e3ebed' } }
      },
      series: [
        {
          name: activeTitle.value,
          type: 'line',
          smooth: 0.2,
          symbol: 'circle',
          symbolSize: 7,
          showSymbol: overviewData.value.length <= 8,
          color: COLOR_POS,
          lineStyle: { width: 3 },
          data: overviewData.value.map((d) => d.value),
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: '#28b89960' },
              { offset: 1, color: '#28b89904' }
            ])
          }
        }
      ]
    }
    overviewChart.setOption(option, { notMerge: true })
  } else {
    const option: EChartsOption = {
      tooltip: { trigger: 'item' },
      legend: { top: '2%', type: 'scroll', left: 'center' },
      color: ['#139888', '#548ccf', '#eda852', '#9577ca', '#7bc5bb', '#70a6b2'],
      series: [
        {
          name: '库存分布',
          type: 'pie',
          radius: ['40%', '70%'],
          avoidLabelOverlap: true,
          center: ['50%', '55%'],
          label: { show: true, formatter: '{b}: {c}' },
          data: stockData.value
        }
      ]
    }
    overviewChart.setOption(option, { notMerge: true })
  }
}

async function changeTrend(i: number) {
  activeDot.value = i
  trendLoading.value = true
  trendError.value = ''
  overviewChart?.clear()
  overviewData.value = []
  stockData.value = []
  const version = overviewVersion + 1
  try {
    await fetchOverviewData(i)
  } catch {
    // 当前请求失败时显示重试入口，过期请求不会替换新数据。
  } finally {
    if (overviewVersion === version) trendLoading.value = false
  }
}

function drawFunds() {
  if (!fundsRef.value) return
  if (!fundsChart) fundsChart = echarts.init(fundsRef.value)

  const categories = fundsData.value.map((d) => d.name)
  const seriesData = fundsData.value.map((d) => ({
    value: d.value,
    itemStyle: { color: d.value >= 0 ? COLOR_POS : COLOR_NEG }
  }))

  // 一个简单的换行函数：每 6 个字符换一行，你可以根据实际长度调整
  const wrapLabel = (value: string) => {
    const maxLen = 7 // 每行最多几个字符
    if (!value || value.length <= maxLen) return value
    const lines: string[] = []
    for (let i = 0; i < value.length; i += maxLen) {
      lines.push(value.slice(i, i + maxLen))
    }
    return lines.join('\n') // 用换行符分行
  }

  const option: EChartsOption = {
    tooltip: { trigger: 'item', formatter: '{b}：{c}' },
    grid: { top: 20, left: 10, right: 16, bottom: 8, containLabel: true },
    xAxis: {
      type: 'category',
      data: categories,
      axisLabel: { color: '#708792', fontSize: 13, formatter: (value: string) => wrapLabel(value) },

      axisLine: { lineStyle: { color: '#ccc' } },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisLabel: { color: '#708792' },
      splitLine: { lineStyle: { type: 'dashed', color: '#e3ebed' } }
    },
    series: [
      {
        type: 'bar',
        data: seriesData,
        barMaxWidth: 42,
        label: { show: true, position: 'top', color: '#333', fontWeight: 600, formatter: '{c}' },
        itemStyle: { borderRadius: [4, 4, 0, 0] }
      }
    ]
  }

  fundsChart.setOption(option)
}

/* ========================= 生命周期 ========================= */
const resizeCharts = () => {
  overviewChart?.resize()
  fundsChart?.resize()
}
let chartObserver: ResizeObserver | undefined
onMounted(async () => {
  chartObserver = new ResizeObserver(resizeCharts)
  if (overviewRef.value) chartObserver.observe(overviewRef.value)
  if (fundsRef.value) chartObserver.observe(fundsRef.value)
  const results = await Promise.allSettled([
    fetchStatistics(),
    fetchShortcuts(),
    fetchSummary(),
    fetchAssets(),
    fetchFundsData(),
    fetchOverviewData(0)
  ])
  failedSections.value = results.filter((result) => result.status === 'rejected').length
  dashboardLoading.value = false
})

onBeforeUnmount(() => {
  overviewVersion++
  chartObserver?.disconnect()
  overviewChart?.dispose()
  fundsChart?.dispose()
})
</script>

<template>
  <div class="home">
    <PageGuide />
    <aside v-if="workspaceSettings.company || workspaceSettings.notice" class="company-notice">
      <strong v-if="workspaceSettings.company">{{ workspaceSettings.company }}</strong>
      <span v-if="workspaceSettings.notice">公告　{{ workspaceSettings.notice }}</span>
    </aside>
    <el-alert
      v-if="failedSections"
      title="部分统计加载失败，可继续使用业务入口，稍后刷新重试。"
      type="warning"
      :closable="false"
      show-icon
    />
    <button class="task-entry" type="button" @click="router.push('/work-tasks')">
      <el-icon><Tickets /></el-icon>
      <strong>任务表</strong>
      <span>按负责人查看往来单位、单据进度和跟进记录</span>
      <el-icon><ArrowRight /></el-icon>
    </button>
    <DocumentShortcuts :entries="destinations" />
    <section aria-label="今日经营概览">
      <div class="dashboard-section-heading">
        <h2>今日经营概览</h2>
        <el-tooltip
          placement="top"
          content="对比值按今日数值除以昨日数值计算。今日为零时显示 0%，昨日为零且今日有数值时显示 100%。"
        >
          <button class="comparison" type="button">
            <el-icon><InfoFilled /></el-icon>昨日对比说明
          </button>
        </el-tooltip>
      </div>
      <div v-if="kpis.length || dashboardLoading" v-loading="dashboardLoading" class="top-row">
        <button
          v-for="item in kpis"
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
            <small v-if="activeDot < 6 && overviewData.length" class="trend-period">
              {{ overviewData[0].date }} 至 {{ overviewData[overviewData.length - 1].date }}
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
        <div v-loading="trendLoading" class="chart-panel">
          <div
            ref="overviewRef"
            class="chart"
            role="img"
            :aria-label="activeTitle + '统计图'"
          ></div>
          <el-empty
            v-if="
              !dashboardLoading &&
              !trendLoading &&
              !(activeDot < 6 ? overviewData.length : stockData.length)
            "
            :description="trendError || '暂无可用统计数据'"
            :image-size="64"
          >
            <el-button v-if="trendError" @click="changeTrend(activeDot)">重新加载</el-button>
          </el-empty>
        </div>
      </div>
      <GettingStarted class="panel" />
    </div>

    <div class="section">
      <div class="panel">
        <h2>常用功能</h2>
        <div class="shortcuts">
          <button
            v-for="s in shortcuts"
            :key="s.to"
            type="button"
            class="shortcut"
            @click="go(s.to)"
          >
            {{ s.label }}<el-icon><ArrowRight /></el-icon>
          </button>
          <p v-if="!shortcuts.length" class="dashboard-empty">可从业务入口或顶部功能搜索开始。</p>
        </div>
      </div>
      <div class="panel">
        <h2>汇总信息</h2>
        <div class="summary">
          <button
            v-for="s in summary"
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
    <div class="section bottom">
      <div class="panel">
        <h2>资产数据</h2>
        <div v-if="assets.length" class="total">
          总资产
          {{
            totalAsset.toLocaleString('zh-CN', {
              minimumFractionDigits: 2,
              maximumFractionDigits: 2
            })
          }}
          元
        </div>
        <el-empty v-else-if="!dashboardLoading" description="暂无可用资产数据" :image-size="64" />
        <button
          v-for="a in assets"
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
        <h2>资金数据</h2>
        <div class="chart-panel">
          <div ref="fundsRef" class="funds-chart" role="img" aria-label="资金统计图"></div>
          <el-empty
            v-if="!dashboardLoading && !fundsData.length"
            description="暂无可用资金数据"
            :image-size="64"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.company-notice { display: flex; gap: 6px 20px; flex-wrap: wrap; overflow-wrap: anywhere; color: var(--psi-ink, #213341); padding: 12px 16px; border-radius: 10px; background: #edf7f5; margin-bottom: 14px; }
.company-notice span { white-space: pre-wrap; }
.home {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding-bottom: 8px;
  color: var(--psi-ink);
  font-variant-numeric: tabular-nums;
}
h2 {
  font-size: 17px;
  font-weight: 660;
  line-height: 1.5;
}
.task-entry {
  width: 100%; display: flex; align-items: center; gap: 12px; padding: 14px 18px;
  border-radius: 12px; border: 1px solid #b9ded9; background: #f0fbf9; color: #09665f;
  text-align: left; cursor: pointer;
}
.task-entry:hover { border-color: #15877e; }
.task-entry strong { flex-shrink: 0; font-size: 16px; }
.task-entry span { flex: 1; color: #405d64; }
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
.dashboard-empty {
  grid-column: 1/-1;
  font-size: 13px;
  color: var(--psi-muted);
}
.total {
  padding: 18px 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--psi-accent);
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
