<script setup lang="ts">
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { onMounted, reactive, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import { TransferAPI } from '@/apis/finance'
import CashReview from '../CashReview.vue'
import { usePageRevisit } from '@/composables/usePageRevisit'
import QuickLookup from '@/components/goodSearchConpoent/QuickLookup.vue'
import TransferFormDetail from './transferFormDetail.vue'

type Transfer = { id: string; number: string; frame?: string; time: string; total: number;
  people?: string; user?: string; User?: string; examine: number }
const rows = shallowRef<Transfer[]>([])
const filters = reactive({ number: '', dates: [] as string[], status: '' })
const applied = shallowRef<Record<string, unknown>>({})
const page = ref(1)
const size = ref(10)
const total = ref(0)
const busy = ref(false)
const failed = ref(false)
const current = ref('')
const opened = ref(false)
const review = ref<InstanceType<typeof CashReview>>()
let last = 0
async function load() {
  const ticket = ++last
  busy.value = true
  failed.value = false
  try {
    const result = await TransferAPI.list({ ...applied.value, pageIndex: page.value, pageSize: size.value })
    if (ticket !== last) return
    if (result?.code !== 10000 || !result.data) throw new Error()
    rows.value = result.data.rows || []
    total.value = Number(result.data.total ?? rows.value.length)
  } catch {
    if (ticket !== last) return
    rows.value = []
    total.value = 0
    failed.value = true
  } finally {
    if (ticket === last) busy.value = false
  }
}
function search() {
  const params: Record<string, unknown> = {}
  if (filters.number.trim()) params.number = filters.number.trim()
  if (filters.dates?.length === 2) [params.time, params.leaveTime] = filters.dates
  if (filters.status) params.examine = filters.status
  applied.value = params
  page.value = 1
  load()
}
function reset() {
  Object.assign(filters, { number: '', dates: [], status: '' })
  search()
}
function view(row: Transfer) {
  if (!row.id) { ElMessage.warning('原单缺少关联编号，暂时无法查看明细'); return }
  current.value = String(row.id)
  opened.value = true
}
onMounted(load)
usePageRevisit(load)
</script>

<template>
  <div class="register-page">
    <section v-show="!opened" class="transfer-register">
      <el-alert type="info" :closable="false" show-icon
        title="点“查看明细”核对账户和入账状态。历史转账缺少凭据时，请核对两边的流水。" />
      <header>
        <QuickLookup v-model="filters.number" label="单据编号" @search="search" @reset="reset" />
        <el-date-picker v-model="filters.dates" type="daterange" value-format="YYYY-MM-DD"
          start-placeholder="开始日期" end-placeholder="结束日期" @change="search" />
        <el-select v-model="filters.status" clearable placeholder="全部审核状态" style="width: 158px" @change="search">
          <el-option label="未审核" value="0" />
          <el-option label="已审核" value="1" />
        </el-select>
        <el-button :loading="busy" @click="load">刷新</el-button>
      </header>
      <el-table v-loading="busy" :data="rows" height="100%" :empty-text="failed ? '查单失败，请刷新重试' : '没有符合条件的转账单，可重置筛选'">
        <el-table-column prop="number" label="单据编号" min-width="210" />
        <el-table-column prop="time" label="日期" min-width="113" />
        <el-table-column label="单据金额（元）" align="right" min-width="130">
          <template #default="{ row }">{{ row.total == null ? '—' : Number(row.total).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="frame" label="所属组织" min-width="125" />
        <el-table-column label="制单人" min-width="100">
          <template #default="{ row }">{{ row.user || row.User || '—' }}</template>
        </el-table-column>
        <el-table-column prop="people" label="关联人员" min-width="105" />
        <el-table-column label="原单状态" width="100">
          <template #default="{ row }">{{ Number(row.examine) === 1 ? '已审核' : '未审核' }}</template>
        </el-table-column>
        <el-table-column label="操作" fixed="right" width="94">
          <template #default="{ row }"><el-button link type="primary" @click="view(row)">查看明细</el-button></template>
        </el-table-column>
      </el-table>
      <footer>
        <el-pagination v-model:current-page="page" v-model:page-size="size" :total="total" :page-sizes="[10,20,50]"
          layout="total, sizes, prev, pager, next" @current-change="load" @size-change="page = 1; load()" />
      </footer>
    </section>
    <DocumentPanel v-if="opened" class="transfer-detail" title="转账单明细"
      back="返回转账单列表" :busy="review?.busy" @close="opened = false">
      <TransferFormDetail :key="current" :id="current" />
      <CashReview ref="review" :id="current" kind="transfer" @changed="opened = false; load()" @discarded="opened = false; load()" />
    </DocumentPanel>
  </div>
</template>

<style scoped>
.register-page { height: 100%; min-width: 0; }
.transfer-register { display: grid; grid-template-rows: auto auto minmax(220px, 1fr) auto; gap: 16px; height: 100%;
  box-sizing: border-box; overflow: auto; padding: clamp(12px, 2vw, 22px); border-radius: 12px; background: white; }
.transfer-register > * { min-width: 0; }
header { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
header :deep(.el-date-editor) { max-width: 320px; }
footer { overflow-x: auto; }
</style>
