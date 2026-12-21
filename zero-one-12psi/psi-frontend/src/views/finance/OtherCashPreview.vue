<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { generateBillNumber } from '@/utils/billNumber'
import Customer from '@/components/goodSearchConpoent/Customer.vue'
import Supplier from '@/components/goodSearchConpoent/Supplier.vue'
import Account from '@/components/goodSearchConpoent/Account.vue'
import PeopleList from '@/components/goodSearchConpoent/PeopleList.vue'

const props = defineProps<{ income: boolean }>()
const title = props.income ? '收入' : '支出'
const paid = props.income ? '预计收款' : '预计付款'
const categories = props.income
  ? ['服务收入', '其他业务收入', '营业外收入']
  : ['人力成本', '租金支出', '水电物业费', '运输物流费', '其他支出']
const labels = { party: props.income ? '客户' : '供应商', account: '结算账户', people: '关联人员' }
type Picker = keyof typeof labels
const picker = ref<Picker>('party')
const picking = ref(false)
const more = ref<HTMLDetailsElement>()
function freshForm() {
  return {
    date: new Intl.DateTimeFormat('sv-SE', { year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()),
    number: generateBillNumber(props.income ? 'QTSRD' : 'QTZCD'),
    party: '', account: '', people: '', note: '', actual: '', payment: ''
  }
}
const form = reactive(freshForm())
let rowKey = 0
const blank = () => ({ id: ++rowKey, category: '', amount: '', note: '' })
const rows = ref([blank()])
const valid = (amount: string) => /^\d{1,12}(?:\.\d{1,2})?$/.test(amount)
const cents = computed(() => rows.value.reduce((sum, row) => sum + Math.round(Number(row.amount) * 100), 0))
const total = computed(() => {
  if (rows.value.some(row => row.amount && !valid(row.amount)) || !Number.isSafeInteger(cents.value)) return ''
  return (cents.value / 100).toFixed(2)
})
function select(result: { name?: string }) {
  if (result.name) form[picker.value] = result.name
  picking.value = false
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
  if (!total.value || (form.actual && !valid(form.actual)) || (form.payment && !valid(form.payment))) {
    if (more.value) more.value.open = true
    ElMessage.warning('请检查合计与补充信息中的金额，最多两位小数')
    return
  }
  const { utils, writeFile } = await import('xlsx')
  const book = utils.book_new()
  const sheet = utils.json_to_sheet(rows.value.map(row => ({
    试算编号: form.number, 日期: form.date, [labels.party]: form.party,
    [title + '类别']: row.category, 金额: Number(row.amount), 备注: row.note, 状态: '试算，未入账'
  })))
  sheet['!cols'] = [36, 15, 22, 22, 16, 32, 20].map(wch => ({ wch }))
  utils.book_append_sheet(book, sheet, title + '试算')
  const summary = utils.json_to_sheet([{
    试算编号: form.number, 合计: Number(total.value), 实际金额: Number(form.actual || total.value),
    [paid]: Number(form.payment || form.actual || total.value), 结算账户: form.account,
    关联人员: form.people, 备注: form.note, 状态: '试算，未入账'
  }])
  summary['!cols'] = [36, 16, 16, 16, 24, 20, 32, 20].map(wch => ({ wch }))
  utils.book_append_sheet(book, summary, '汇总')
  writeFile(book, form.number + '-试算.xlsx')
}
</script>

<template>
  <section class="cash-preview">
    <el-alert type="warning" :closable="false" show-icon
      :title="'本页仅供试算，不会保存单据或改变账户余额。' + (income ? '客户付货款，请用收款单。' : '向供应商付货款，请用付款单。')" />
    <header>
      <label>试算日期<el-date-picker v-model="form.date" type="date" value-format="YYYY-MM-DD" :clearable="false" /></label>
      <label class="number">试算编号<el-input readonly :title="form.number" :model-value="form.number" /></label>
      <div class="buttons">
        <el-button @click="clear">清空试算</el-button>
        <el-button type="primary" @click="download">下载试算表</el-button>
      </div>
    </header>
    <el-table :data="rows" row-key="id" max-height="380">
      <el-table-column type="index" label="序号" width="62" />
      <el-table-column :label="title + '类别'" min-width="180">
        <template #default="{ row }">
          <el-select v-model="row.category" filterable allow-create default-first-option clearable placeholder="选择或输入类别">
            <el-option v-for="name in categories" :key="name" :label="name" :value="name" />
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
      <strong aria-live="polite">{{ title }}合计 {{ total ? '¥' + total : '请检查金额' }}</strong>
    </footer>
    <details ref="more">
      <summary>补充{{ labels.party }}、账户和预计{{ income ? '收款' : '付款' }}金额（选填）</summary>
      <div class="optional">
        <label v-for="(label, key) in labels" :key="key">{{ label }}
          <span>
            <el-button @click="picker = key; picking = true">{{ form[key] || '选择' + label }}</el-button>
            <el-button v-if="form[key]" link @click="form[key] = ''">清除</el-button>
          </span>
        </label>
        <label>实际金额<el-input v-model.trim="form.actual" inputmode="decimal" :placeholder="total" /></label>
        <label>{{ paid }}<el-input v-model.trim="form.payment" inputmode="decimal" :placeholder="form.actual || total" /></label>
        <label>备注<el-input v-model="form.note" placeholder="整张试算表的备注" /></label>
      </div>
    </details>
    <el-dialog v-model="picking" :title="'选择' + labels[picker]" width="min(740px, 95vw)" append-to-body destroy-on-close>
      <Account v-if="picker === 'account'" @search="select" />
      <PeopleList v-else-if="picker === 'people'" @search="select" />
      <Customer v-else-if="income" @search="select" />
      <Supplier v-else @search="select" />
    </el-dialog>
  </section>
</template>

<style scoped>
.cash-preview { background: white; border-radius: 12px; padding: clamp(12px, 2vw, 24px); overflow: auto; }
header, footer, .optional { display: flex; flex-wrap: wrap; align-items: end; gap: 16px; margin: 18px 0; }
label { display: grid; gap: 6px; font-size: 14px; max-width: 100%; color: #44526a; }
.number { width: min(305px, 100%); }
.buttons { margin-left: auto; }
footer { align-items: center; justify-content: space-between; color: #163769; }
small { color: #b03326; }
details { border-top: 1px solid #e1e7ef; padding-top: 16px; }
summary { cursor: pointer; color: #245aaf; font-size: 14px; }
</style>
