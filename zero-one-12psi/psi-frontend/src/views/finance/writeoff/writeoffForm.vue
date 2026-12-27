<script setup lang="ts">
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { onMounted, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import { WriteoffAPI } from '@/apis/finance'
import QuickLookup from '@/components/goodSearchConpoent/QuickLookup.vue'
import { billCodeToLabel } from '@/utils/billMold'
import { usePageRevisit } from '@/composables/usePageRevisit'

type Line = {
  number: string; time: string; frame: string; customer: string; supplier: string; people: string
  user: string; bill: string; examine: string | number; money: string | number; data: string
}
const fields = [
  ['number','核销单号'], ['time','单据日期'], ['customer','客户'], ['supplier','供应商'],
  ['bill','核销项目'], ['money','本行金额（元）'], ['examine','原单状态'],
  ['frame','所属组织'], ['people','经办人'], ['user','制单人'], ['data','备注']
] as const
const types = ['预收冲应收','预付冲应付','应收冲应付','销退冲销售','购退冲采购']
const empty = () => ({ number: '', customer: '', supplier: '', people: '', user: '', data: '',
  dates: [] as string[], examine: undefined as number | undefined, type: undefined as number | undefined })
const filters = ref(empty())
const advanced = ref(false)
const rows = shallowRef<Line[]>([])
const total = ref(0)
const current = ref(1)
const size = ref(30)
const busy = ref(false)
const failed = ref(false)
const exporting = ref(false)
const detail = shallowRef<Line>()
const open = ref(false)
let applied: Record<string, unknown> = {}
let version = 0

function display(row: Line, key: keyof Line) {
  const value = String(row[key] ?? '').trim()
  if (!value) return '—'
  if (key === 'time') return value.slice(0,10)
  if (key === 'bill') return billCodeToLabel(value)
  if (key === 'money' && Number.isFinite(Number(value))) return Number(value).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
  if (key === 'examine') return value === '1' ? '已审核' : value === '0' ? '未审核' : value
  return value
}
async function load(pageIndex: number) {
  const request = ++version
  busy.value = true
  failed.value = false
  open.value = false
  try {
    const res = await WriteoffAPI.writtenBills({ ...applied, pageIndex, pageSize: size.value })
    if (request !== version) return
    if (res?.code !== 10000 || !Array.isArray(res.data?.rows)) throw new Error()
    rows.value = res.data.rows
    total.value = Number(res.data.total ?? rows.value.length)
    current.value = pageIndex
  } catch {
    if (request !== version) return
    rows.value = []
    total.value = 0
    failed.value = true
  } finally {
    if (request === version) busy.value = false
  }
}
function search() {
  const { dates, ...rest } = filters.value
  applied = Object.fromEntries(Object.entries(rest).filter(([,v]) => v != null && String(v).trim() !== '')
    .map(([key, v]) => [key, typeof v === 'string' ? v.trim() : v]))
  if (dates?.length === 2) {
    applied.startTime = dates[0] + ' 00:00:00'
    applied.endTime = dates[1] + ' 23:59:59'
  }
  return load(1)
}
function reset() {
  filters.value = empty()
  advanced.value = false
  return search()
}
function view(row: Line) {
  detail.value = row
  open.value = true
}
async function download() {
  if (busy.value || !rows.value.length || exporting.value) return
  exporting.value = true
  const page = current.value
  const lines = rows.value.map(row => fields.map(([key]) =>
    key === 'money' && row.money != null && Number.isFinite(Number(row.money)) ? Number(row.money) : display(row,key)))
  try {
    const { utils, writeFile } = await import('xlsx')
    const book = utils.book_new()
    const sheet = utils.aoa_to_sheet([fields.map(([,label]) => label), ...lines])
    sheet['!cols'] = fields.map(([key]) => ({ wch: key === 'number' ? 32 : 22 }))
    utils.book_append_sheet(book, sheet, '独立核销明细')
    writeFile(book, '核销记录-第' + page + '页.xlsx')
  } catch { ElMessage.error('导出失败，请重试') }
  finally { exporting.value = false }
}
onMounted(() => load(1))
usePageRevisit(() => load(current.value))
</script>

<template>
  <div class="register-page">
    <section v-show="!open" class="writeoff-report">
      <p>这里按明细行显示独立核销记录，同一单号可能有多行。收付款时的核销结果请到对应的收款单或付款单核对。</p>
      <div class="toolbar">
        <QuickLookup v-model="filters.number" label="单据编号" @search="search" @reset="reset" />
        <el-button :aria-expanded="advanced" @click="advanced = !advanced">{{ advanced ? '收起筛选' : '更多筛选' }}</el-button>
        <el-button :loading="exporting" :disabled="busy || !rows.length" @click="download">导出本页</el-button>
        <el-button :disabled="busy" @click="load(current)">刷新</el-button>
      </div>
      <div v-if="advanced" class="conditions filter-panel">
        <label>日期范围<el-date-picker v-model="filters.dates" type="daterange" value-format="YYYY-MM-DD"
          start-placeholder="开始日期" end-placeholder="结束日期" clearable /></label>
        <label>原单状态<el-select v-model="filters.examine" clearable placeholder="全部状态">
          <el-option label="未审核" :value="0" /><el-option label="已审核" :value="1" />
        </el-select></label>
        <label>核销类型<el-select v-model="filters.type" clearable placeholder="全部类型">
          <el-option v-for="(type,i) in types" :key="type" :value="i" :label="type" />
        </el-select></label>
        <label>客户<el-input v-model="filters.customer" clearable placeholder="输入客户" @keyup.enter="search" /></label>
        <label>供应商<el-input v-model="filters.supplier" clearable placeholder="输入供应商" @keyup.enter="search" /></label>
        <label>经办人<el-input v-model="filters.people" clearable placeholder="输入经办人" @keyup.enter="search" /></label>
        <label>制单人<el-input v-model="filters.user" clearable placeholder="输入制单人" @keyup.enter="search" /></label>
        <label>备注<el-input v-model="filters.data" clearable placeholder="输入备注关键词" @keyup.enter="search" /></label>
        <el-button type="primary" @click="search">应用筛选</el-button>
      </div>
      <el-alert v-if="failed" type="error" title="核销记录读取失败，请刷新重试" :closable="false" />
      <el-table v-else v-loading="busy" :data="rows" stripe empty-text="没有符合条件的核销记录" max-height="560">
        <el-table-column v-for="[key,label] in fields" :key="key" :label="label" :align="key === 'money' ? 'right' : 'left'"
          :min-width="key === 'number' ? 235 : 135">
          <template #default="{ row }">
            <el-button v-if="key === 'number'" link type="primary" @click="view(row)">{{ display(row,key) }}</el-button>
            <span v-else>{{ display(row,key) }}</span>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination v-if="total" :current-page="current" :page-size="size" :page-sizes="[15,30,60,100]"
        :total="total" layout="total, sizes, prev, pager, next" @current-change="load" @size-change="size = $event; load(1)" />
    </section>
    <DocumentPanel v-if="open" class="writeoff-detail" title="核销明细 · 只读"
      back="返回核销记录" @close="open = false">
      <el-descriptions v-if="detail" :column="1" border>
        <el-descriptions-item v-for="[key,label] in fields" :key="key" :label="label">{{ display(detail,key) }}</el-descriptions-item>
      </el-descriptions>
    </DocumentPanel>
  </div>
</template>

<style scoped>
.register-page { height: 100%; min-width: 0; }
.writeoff-report { padding: 18px; border-radius: 12px; background: var(--el-bg-color); overflow: auto; }
p { margin: 0 0 16px; line-height: 1.7; color: var(--el-text-color-regular); }
.toolbar, .conditions { display: flex; flex-wrap: wrap; align-items: end; gap: 12px; margin-bottom: 14px; }
.toolbar .el-button, .conditions .el-button { margin: 0; }
.conditions label { display: grid; gap: 6px; width: 190px; font-size: 14px; }
.conditions label:first-child { width: min(100%, 330px); }
.conditions :deep(.el-range-editor) { width: 100%; }
.el-pagination { margin-top: 14px; overflow: auto; }
</style>
