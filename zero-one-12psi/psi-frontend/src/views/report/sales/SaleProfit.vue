<template>
  <div class="sys area profit-report">
    <GoodSearch v-model="form" :config="searchConfig" :default-days="0" track-picker-ids track-user-id @search="search" />
    <div class="profit-actions">
      <span>只统计已审核销售单，不含退货。毛利 = 含税销售额 − 销售成本</span>
      <el-switch v-model="details" active-text="显示商品明细" @change="load(1)" />
      <el-button @click="load(page)" :loading="loading">刷新</el-button>
      <el-button type="primary" :loading="exporting" :disabled="loading || !total" @click="exportReport">
        导出全部
      </el-button>
    </div>
    <el-alert v-if="error" :title="error" type="error" :closable="false" />
    <el-table
      :key="String(details)"
      v-loading="loading"
      :data="rows"
      :default-expand-all="details"
      stripe
      height="100%"
      empty-text="没有符合条件的已审核销售单"
    >
      <el-table-column v-if="details" type="expand">
        <template #default="{ row }">
          <el-table :data="row.list || []" size="small" empty-text="该单据没有商品明细">
            <el-table-column prop="goodsName" label="商品" min-width="160" />
            <el-table-column prop="attr" label="属性" min-width="90" />
            <el-table-column prop="unit" label="单位" width="70" />
            <el-table-column v-for="[key, label] of lines" :key="key" :label="label" :prop="key" align="right" min-width="106">
              <template #default="{ row: line }">{{ display(key, line[key]) }}</template>
            </el-table-column>
          </el-table>
        </template>
      </el-table-column>
      <el-table-column prop="number" label="销售单号" min-width="186" fixed />
      <el-table-column prop="customer" label="客户" min-width="150" />
      <el-table-column v-for="[key, label] of amounts" :key="key" :label="label" :prop="key" align="right" min-width="114">
        <template #default="{ row }">{{ display(key, row[key]) }}</template>
      </el-table-column>
      <el-table-column label="核销状态" width="105">
        <template #default="{ row }">{{ status[String(row.nucleus)] || '—' }}</template>
      </el-table-column>
      <el-table-column prop="time" label="单据日期" width="120" />
      <el-table-column prop="frame" label="所属组织" min-width="130" />
      <el-table-column prop="user" label="制单人" min-width="110" />
      <el-table-column prop="people" label="关联人员" min-width="110" />
      <el-table-column prop="data" label="备注" min-width="160" />
    </el-table>
    <div class="profit-pages">
      <el-pagination
        :current-page="page" :page-size="size" :page-sizes="[10, 20, 30, 50]"
        :total="total" layout="total, sizes, prev, pager, next, jumper"
        @current-change="load($event)"
        @size-change="load(1, $event)"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import GoodSearch from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent/type'
import { downloadExportBlob } from '@/utils/reportMappers'
import {
  salesProfitUsingGet, salesProfitOpenApiExportUsingGet,
  type SalesProfitRow, type SalesProfitLine
} from '@/apis/openapi-apifox/xiaoshoulirunbiao'

const searchConfig: GoodSearchConfig = {
  inline: true, showNumber: true, showCustomer: true, showBillDate: true,
  showPeople: true, showUser: true, showGoods: false, showSupplier: false,
  showExamine: false, showState: false, showRemark: false, showArrivalDate: false
}
const amounts: [keyof SalesProfitRow, string][] = [
  ['actual', '含税销售额'], ['buy', '销售成本'], ['grossProfit', '毛利'],
  ['grossProfitMargin', '毛利率'], ['cost', '单据费用'], ['netProfit', '净利'],
  ['netProfitMargin', '净利率'], ['total', '未税金额'], ['discount', '优惠金额'], ['money', '核销金额']
]
const lines: [keyof SalesProfitLine, string][] = [
  ['nums', '数量'], ['price', '单价'], ['discountInfo', '优惠金额'], ['totalInfo', '未税金额'],
  ['tax', '税额'], ['tpt', '价税合计'], ['buy', '销售成本'], ['grossProfit', '毛利'], ['grossProfitMargin', '毛利率']
]
const status: Record<string, string> = { 0: '未核销', 1: '部分核销', 2: '已核销' }
const formatter = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 4 })
function display(key: string, value: unknown) {
  if (value == null || value === '' || !Number.isFinite(Number(value))) return '—'
  const n = Number(value)
  return formatter.format(n) + (key.endsWith('Margin') ? '%' : '')
}

const form = ref<SearchFormData>({})
const rows = shallowRef<SalesProfitRow[]>([])
const details = ref(false)
const page = ref(1)
const size = ref(10)
const total = ref(0)
const loading = ref(false)
const exporting = ref(false)
const error = ref('')
let filters: Record<string, string> = {}
let sequence = 0

function search(input: SearchFormData) {
  filters = {}
  for (const [key, value] of Object.entries({
    customer: input.customerId, number: input.number, user: input.userId || input.user, people: input.people,
    beginTime: input.startTime, leftTime: input.endTime
  })) {
    if (value != null && String(value).trim()) filters[key] = String(value).trim()
  }
  load(1)
}

function params(pageIndex: number, pageSize: number) {
  return { ...filters, pageIndex, pageSize, data: details.value ? '显示明细' : '隐藏明细' }
}

async function load(next: number, count = size.value): Promise<void> {
  const request = ++sequence
  loading.value = true
  error.value = ''
  try {
    const res = await salesProfitUsingGet({ params: params(next, count) })
    if (request !== sequence) return
    if (res?.code !== 10000 || !Array.isArray(res.data?.rows)) {
      throw new Error(res?.message || '加载销售利润表失败，请刷新重试')
    }
    const found = Number(res.data.total) || 0
    const last = Math.max(1, Math.ceil(found / count))
    if (next > last) return load(last, count)
    rows.value = res.data.rows
    page.value = next
    size.value = count
    total.value = found
  } catch (e) {
    if (request !== sequence) return
    rows.value = []
    total.value = 0
    page.value = 1
    error.value = e instanceof Error ? e.message : '加载失败，请刷新重试'
  } finally {
    if (request === sequence) loading.value = false
  }
}

async function exportReport() {
  exporting.value = true
  try {
    const res = await salesProfitOpenApiExportUsingGet({ params: params(1, total.value) })
    downloadExportBlob(res, '销售利润表_' + new Date().toISOString().slice(0, 10) + '.xlsx')
  } catch (e) {
    ElMessage.error(e instanceof Error ? e.message : '导出失败，请重试')
  } finally {
    exporting.value = false
  }
}
onMounted(() => load(1))
</script>

<style scoped>
.profit-report {
  display: flex;
  flex-direction: column;
  gap: 12px;
  height: 100%;
  min-height: 0;
}
.profit-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.profit-actions > span {
  margin-right: auto;
  font-size: 13px;
  color: var(--el-text-color-regular);
}
.profit-actions .el-button { margin-left: 0; }
.profit-report > .el-table { flex: 1; min-height: 220px; }
.profit-pages { overflow-x: auto; flex-shrink: 0; }
</style>
