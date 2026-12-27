<script setup lang="ts">
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { computed, onMounted, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import { OtherExpenseDocAPI, OtherIncomeDocAPI } from '@/apis/finance/otherDocuments'
import GoodSearchForm from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent/type'
import CashReview from './CashReview.vue'
import { usePageRevisit } from '@/composables/usePageRevisit'

type RecordRow = {
  id: string
  number: string; time: string; customer?: string; supplier?: string; account?: string; frame?: string
  people?: string; user?: string; data?: string; examine: number; nucleus: number
  total: number; actual: number; money: number; writeOffAmount?: number
}
const props = defineProps<{ income: boolean }>()
const title = props.income ? '其他收入' : '其他支出'
const party = props.income ? '客户' : '供应商'
const paid = props.income ? '单据收款' : '单据付款'
const api = props.income ? OtherIncomeDocAPI : OtherExpenseDocAPI
const search = ref<SearchFormData>({})
const filters: GoodSearchConfig = {
  inline: false, showGoods: false, showSupplier: !props.income, showCustomer: props.income,
  showAccount: true, showWarehouse: false, showPeople: true, showUser: true, showNumber: true,
  showBillDate: true, showArrivalDate: false, showExamine: false, showState: false, showRemark: true,
  customFields: [
    { key: 'audit', label: '审核状态', type: 'select', options: [
      { label: '未审核', value: '0' }, { label: '已审核', value: '1' }
    ] },
    { key: 'settled', label: '核销状态', type: 'select', options: [
      { label: '未核销', value: '0' }, { label: '部分核销', value: '1' }, { label: '已核销', value: '2' }
    ] }
  ]
}
const page = ref(1)
const size = ref(10)
const total = ref(0)
const rows = shallowRef<RecordRow[]>([])
const selected = ref<RecordRow>()
const opened = ref(false)
const review = ref<InstanceType<typeof CashReview>>()
const busy = ref(false)
const applied = shallowRef<Record<string, unknown>>({})
let requestId = 0
const format = new Intl.NumberFormat('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
const currency = (value?: number) => value == null ? '—' : '¥' + format.format(Number(value))
const name = (row: RecordRow) => (props.income ? row.customer : row.supplier) || '—'
const status = (row: RecordRow) => Number(row.examine) === 1 ? '已审核' : '未审核'
const settled = (row: RecordRow) => ['未核销', '部分核销', '已核销'][Number(row.nucleus)] || '—'
const subtotal = computed(() => currency(rows.value.reduce((amount, row) => amount + Number(row.money || 0), 0)))

async function load() {
  const ticket = ++requestId
  busy.value = true
  opened.value = false
  try {
    const result = await api.list({ ...applied.value, pageIndex: page.value, pageSize: size.value })
    if (ticket !== requestId) return
    if (result?.code !== 10000 || !result.data) throw new Error('查询失败')
    rows.value = result.data.rows || []
    total.value = Number(result.data.total ?? rows.value.length)
  } catch {
    if (ticket !== requestId) return
    rows.value = []
    total.value = 0
    ElMessage.error(title + '查询失败，请重试')
  } finally {
    if (ticket === requestId) busy.value = false
  }
}
function query(form: SearchFormData) {
  if (form.startTime && form.endTime && form.startTime > form.endTime) {
    ElMessage.warning('结束日期不能早于开始日期')
    return
  }
  const params = {
    number: form.number, customer: form.customerId || form.customer, supplier: form.supplierId || form.supplier,
    user: form.user, people: form.people, account: form.account, data: form.data,
    startDate: form.startTime, endDate: form.endTime, examine: form.audit, nucleus: form.settled
  }
  applied.value = Object.fromEntries(Object.entries(params).filter(([, v]) => v != null && v !== ''))
  page.value = 1
  load()
}
function view(row: RecordRow) {
  selected.value = row
  opened.value = true
}
async function exportPage() {
  const snapshot = rows.value
  const { utils, writeFile } = await import('xlsx')
  const sheet = utils.json_to_sheet(snapshot.map(row => ({
    单据编号: row.number, 日期: row.time, 所属组织: row.frame, [party]: name(row), 结算账户: row.account,
    单据金额: row.total, 实际金额: row.actual, [paid]: row.money, 核销金额: row.writeOffAmount,
    审核状态: status(row), 核销状态: settled(row), 制单人: row.user, 关联人员: row.people, 备注: row.data
  })))
  const book = utils.book_new()
  utils.book_append_sheet(book, sheet, title)
  writeFile(book, title + '-本页.xlsx')
}
onMounted(load)
usePageRevisit(load)
</script>

<template>
  <div class="register-page">
    <section v-show="!opened" class="cash-register">
      <header>
        <GoodSearchForm v-model="search" :config="filters" :default-days="0" track-picker-ids @search="query" />
        <div>
          <el-button :disabled="busy || !rows.length" @click="exportPage">导出本页</el-button>
          <el-button :loading="busy" @click="load">刷新</el-button>
        </div>
      </header>
      <p>点“详情”核对账户、审核入账或撤销。历史单据缺少凭据时只可查阅。</p>
      <el-table v-loading="busy" :data="rows" height="100%" empty-text="没有符合条件的记录，可重置筛选后再查">
        <el-table-column label="单号 / 日期" min-width="200">
          <template #default="{ row }">{{ row.number }}<small>{{ row.time }}</small></template>
        </el-table-column>
        <el-table-column :label="party" min-width="125">
          <template #default="{ row }">{{ name(row) }}</template>
        </el-table-column>
        <el-table-column label="结算账户" prop="account" min-width="125" />
        <el-table-column label="实际金额" align="right" min-width="115">
          <template #default="{ row }">{{ currency(row.actual) }}</template>
        </el-table-column>
        <el-table-column :label="paid" align="right" min-width="115">
          <template #default="{ row }">{{ currency(row.money) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">{{ status(row) }}<small>{{ settled(row) }}</small></template>
        </el-table-column>
        <el-table-column label="操作" fixed="right" width="80">
          <template #default="{ row }"><el-button type="primary" link @click="view(row)">详情</el-button></template>
        </el-table-column>
      </el-table>
      <footer>
        <el-pagination v-model:current-page="page" v-model:page-size="size" :page-sizes="[10, 20, 50]"
          :total="total" layout="total, sizes, prev, pager, next" @current-change="load" @size-change="page = 1; load()" />
        <strong>本页{{ paid }}合计 {{ subtotal }}</strong>
      </footer>
    </section>
    <DocumentPanel v-if="opened" class="cash-detail" :title="title + '单详情'"
      :back="'返回' + title + '列表'" :busy="review?.busy" @close="opened = false">
      <dl v-if="selected" class="cash-info">
        <dt>单据编号</dt><dd>{{ selected.number }}</dd>
        <dt>单据日期</dt><dd>{{ selected.time }}</dd>
        <dt>{{ party }}</dt><dd>{{ name(selected) }}</dd>
        <dt>所属组织</dt><dd>{{ selected.frame || '—' }}</dd>
        <dt>结算账户</dt><dd>{{ selected.account || '—' }}</dd>
        <dt>单据金额</dt><dd>{{ currency(selected.total) }}</dd>
        <dt>实际金额</dt><dd>{{ currency(selected.actual) }}</dd>
        <dt>{{ paid }}</dt><dd>{{ currency(selected.money) }}</dd>
        <dt>核销金额</dt><dd>{{ currency(selected.writeOffAmount) }}</dd>
        <dt>状态</dt><dd>{{ status(selected) }} · {{ settled(selected) }}</dd>
        <dt>关联人员</dt><dd>{{ selected.people || '—' }}</dd>
        <dt>制单人</dt><dd>{{ selected.user || '—' }}</dd>
        <dt>备注</dt><dd>{{ selected.data || '无' }}</dd>
      </dl>
      <CashReview ref="review" v-if="selected?.id" :id="selected.id" :kind="income ? 'income' : 'expense'"
        @changed="opened = false; load()" @discarded="opened = false; load()" />
    </DocumentPanel>
  </div>
</template>
<style scoped>
.register-page { height: 100%; min-width: 0; }
.cash-register { display: flex; flex-direction: column; height: 100%; min-height: 400px; background: white; border-radius: 12px; }
header, footer { display: flex; align-items: center; justify-content: space-between; padding: 15px; gap: 12px; flex-wrap: wrap; }
.el-table { flex: 1; min-height: 240px; }
.el-pagination { flex-wrap: wrap; }
small { display: block; color: #5b7285; }
p { padding: 10px 16px; background: #fff7e9; color: #764507; font-size: 13px; }
.cash-info { display: grid; grid-template-columns: auto 1fr; gap: 12px 24px; }
dd { margin: 0; overflow-wrap: anywhere; }
dt { color: #526979; }
</style>
