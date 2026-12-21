<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { generateBillNumber } from '@/utils/billNumber'
import { label, useCashDraft, type Choice } from './cashDraft'
import Customer from '@/components/goodSearchConpoent/Customer.vue'
import Supplier from '@/components/goodSearchConpoent/Supplier.vue'
import CashReview from './CashReview.vue'

const props = defineProps<{ income: boolean }>()
const title = props.income ? '收入' : '支出'
const paid = props.income ? '预计收款' : '预计付款'
const kind = props.income ? 'income' : 'expense'
const { options, error, busy, saved, load, save } = useCashDraft(kind)
const choices = (items?: Choice[]) => (items || []).map(item => ({ value: item.id, label: label(item) }))
const accounts = computed(() => choices(options.value?.accounts))
const picking = ref(false)
const partyLabel = computed(() => props.income ? '客户' : '供应商')
function selectParty(choice: { id: string; name: string }) {
  form.party = String(choice.id)
  form.partyName = choice.name
  picking.value = false
}
const people = computed(() => choices(options.value?.people))
const find = (choices: Choice[] | undefined, id: string) => choices?.find(c => c.id === id)?.name || ''
const more = ref<HTMLDetailsElement>()
function freshForm() {
  return {
    date: new Intl.DateTimeFormat('sv-SE', { year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()),
    number: generateBillNumber(props.income ? 'QTSRD' : 'QTZCD'),
    party: '', partyName: '', account: '', people: '', note: ''
  }
}
const form = reactive(freshForm())
let rowKey = 0
const blank = () => ({ id: ++rowKey, category: '', amount: '', note: '' })
const rows = ref([blank()])
const valid = (amount: string) => /^\d{1,8}(?:\.\d{1,2})?$/.test(amount)
const cents = computed(() => rows.value.reduce((sum, row) => sum + Math.round(Number(row.amount) * 100), 0))
const total = computed(() => {
  if (rows.value.some(row => row.amount && !valid(row.amount)) || !Number.isSafeInteger(cents.value)) return ''
  return (cents.value / 100).toFixed(2)
})
function create() {
  if (!options.value) return
  if (!form.date || !form.account) return ElMessage.warning('请选择日期和结算账户')
  if (!total.value || rows.value.some(r => !r.category || !valid(r.amount) || Number(r.amount) <= 0))
    return ElMessage.warning('请逐行选择类别，填写大于零的实际收付金额')
  const value = Number(total.value)
  const header = {
    frame: options.value.frame, user: options.value.user, number: form.number,
    time: form.date + (props.income ? ' ' : 'T') + '00:00:00',
    total: value, actual: value, money: value, account: form.account,
    people: form.people || null, file: '[]', data: form.note
  }
  const lines = rows.value.map(r => ({ iet: r.category, money: Number(r.amount), data: r.note }))
  save(props.income
    ? { ...header, customer: form.party || null, info: lines }
    : { otherExpense: { ...header, supplier: form.party || null }, otherExpenseInfoList: lines })
}
function another() {
  rows.value = [blank()]
  Object.assign(form, freshForm())
  saved.value = ''
  load()
}
async function clear() {
  try {
    await ElMessageBox.confirm('清空这次试算的全部内容？', '清空试算', {
      confirmButtonText: '清空', cancelButtonText: '取消'
    })
  } catch { return }
  rows.value = [blank()]
  Object.assign(form, freshForm())
  if (more.value) more.value.open = false
}
async function download() {
  const missing = rows.value.findIndex(row => !row.category.trim() || !valid(row.amount))
  if (missing >= 0) {
    ElMessage.warning('请检查第 ' + (missing + 1) + ' 行，选择类别并填写非负金额，最多两位小数')
    return
  }
  if (!total.value) {
    if (more.value) more.value.open = true
    ElMessage.warning('请检查合计与补充信息中的金额，最多两位小数')
    return
  }
  const { utils, writeFile } = await import('xlsx')
  const book = utils.book_new()
  const sheet = utils.json_to_sheet(rows.value.map(row => ({
    试算编号: form.number, 日期: form.date, [props.income ? '客户' : '供应商']: form.partyName,
    [title + '类别']: find(options.value?.categories, row.category), 金额: Number(row.amount), 备注: row.note, 状态: '试算，未入账'
  })))
  sheet['!cols'] = [36, 15, 22, 22, 16, 32, 20].map(wch => ({ wch }))
  utils.book_append_sheet(book, sheet, title + '试算')
  const summary = utils.json_to_sheet([{
    试算编号: form.number, 合计: Number(total.value), 实际金额: Number(total.value),
    [paid]: Number(total.value), 结算账户: find(options.value?.accounts, form.account),
    关联人员: find(options.value?.people, form.people), 备注: form.note, 状态: '试算，未入账'
  }])
  summary['!cols'] = [36, 16, 16, 16, 24, 20, 32, 20].map(wch => ({ wch }))
  utils.book_append_sheet(book, summary, '汇总')
  writeFile(book, form.number + '-试算.xlsx')
}
</script>

<template>
  <section class="cash-preview">
    <el-alert v-if="error" type="error" :closable="false" :title="error">
      <el-button link @click="load">重新加载资料</el-button>
    </el-alert>
    <el-alert v-else type="info" :closable="false" show-icon
      :title="'仅登记已实际' + (income ? '收到的其他收入。客户付货款请用收款单。' : '付出的其他支出。供应商货款请用付款单。') + '保存草稿后，审核才入账。'" />
    <template v-if="saved">
      <CashReview :id="saved" @discarded="another" :kind="kind" />
      <el-button @click="another">再记一笔</el-button>
    </template>
    <div v-else v-loading="busy">
    <header>
      <label>单据日期<el-date-picker v-model="form.date" type="date" value-format="YYYY-MM-DD" :clearable="false" /></label>
      <label class="number">单据编号<el-input readonly :title="form.number" :model-value="form.number" /></label>
      <label>结算账户
        <el-select-v2 v-model="form.account" class="cash-account" :options="accounts" filterable clearable placeholder="选择结算账户" />
      </label>
      <label>{{ partyLabel }}（选填）
        <el-input readonly clearable :model-value="form.partyName" :placeholder="'请选择' + partyLabel"
          @click="picking = true" @keydown.enter="picking = true">
          <template #suffix>
            <el-button v-if="form.party" link @click.stop="form.party = form.partyName = ''">清除</el-button>
          </template>
        </el-input>
      </label>
      <div class="buttons">
        <el-button @click="clear">清空试算</el-button>
        <el-button @click="download">下载试算表</el-button>
      </div>
    </header>
    <el-table :data="rows" row-key="id" max-height="380">
      <el-table-column type="index" label="序号" width="62" />
      <el-table-column :label="title + '类别'" min-width="180">
        <template #default="{ row }">
          <el-select v-model="row.category" filterable clearable placeholder="选择收支类别">
            <el-option v-for="c in options?.categories" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="金额（元）" min-width="150">
        <template #default="{ row }">
          <el-input v-model.trim="row.amount" inputmode="decimal" placeholder="填写金额" />
          <small v-if="row.amount && !valid(row.amount)">请填非负金额，最多两位小数</small>
        </template>
      </el-table-column>
      <el-table-column label="备注（选填）" min-width="170">
        <template #default="{ row }"><el-input v-model="row.note" placeholder="补充说明" /></template>
      </el-table-column>
      <el-table-column label="操作" width="78" fixed="right">
        <template #default="scope">
          <el-button link type="danger" :disabled="rows.length === 1" @click="rows.splice(scope.$index, 1)">移除</el-button>
        </template>
      </el-table-column>
    </el-table>
    <footer>
      <el-button type="primary" plain @click="rows.push(blank())">添加一行</el-button>
      <span v-if="options && !options.categories?.length">请先在辅助资料中新增对应收支类别</span>
      <strong aria-live="polite">{{ title }}合计 {{ total ? '¥' + total : '请检查金额' }}</strong>
      <el-button type="primary" :disabled="!options" @click="create">保存草稿</el-button>
    </footer>
    <details ref="more">
      <summary>人员与备注（选填）</summary>
      <div class="optional">
        <label>人员
          <el-select-v2 v-model="form.people" :options="people" filterable clearable placeholder="选择关联人员" />
        </label>
        <label>备注<el-input v-model="form.note" placeholder="整张单的备注" maxlength="256" /></label>
      </div>
    </details>
    <el-dialog v-model="picking" :title="'选择' + partyLabel" width="min(740px, 95vw)" append-to-body destroy-on-close>
      <Customer v-if="income" @search="selectParty" />
      <Supplier v-else @search="selectParty" />
    </el-dialog>
    </div>
  </section>
</template>

<style scoped>
.cash-preview { background: white; border-radius: 12px; padding: clamp(12px, 2vw, 24px); overflow: auto; }
header, footer, .optional { display: flex; flex-wrap: wrap; align-items: end; gap: 16px; margin: 18px 0; }
label { display: grid; gap: 6px; font-size: 14px; max-width: 100%; color: #44526a; }
.number { width: min(305px, 100%); }
.buttons { margin-left: auto; }
label > .el-select { width: min(260px, 100%); }
label:has(.el-select) { width: min(260px, 100%); }
footer { align-items: center; justify-content: space-between; color: #163769; }
small { color: #b03326; }
details { border-top: 1px solid #e1e7ef; padding-top: 16px; }
summary { cursor: pointer; color: #245aaf; font-size: 14px; }
</style>
