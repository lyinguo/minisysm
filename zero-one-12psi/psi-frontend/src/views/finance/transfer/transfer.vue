<script setup lang="ts">
import { computed, ref } from 'vue'
import { label, today, useCashDraft } from '../cashDraft'
import CashReview from '../CashReview.vue'
import { generateBillNumber } from '@/utils/billNumber'
import TransferFormDetail from './transferFormDetail.vue'

defineProps<{ source?: string | number | null }>()
const number = ref(generateBillNumber('ZZD'))
const date = ref(today())
const { busy: loading, error, options, saved, load, save } = useCashDraft('transfer')
const accounts = computed(() => options.value?.accounts || [])
const from = ref('')
const to = ref('')
const amount = ref('')
const choices = computed(() => accounts.value.map(item => ({ value: item.id, label: label(item) })))
const find = (id: string) => accounts.value.find(item => item.id === id)
const origin = computed(() => find(from.value))
const destination = computed(() => find(to.value))
const prompt = computed(() => {
  if (!origin.value || !destination.value) return '先选转出和转入账户，再填写金额。'
  if (from.value === to.value) return '请选择两个不同的账户。'
  if (!/^\d{1,8}(?:\.\d{1,2})?$/.test(amount.value) || Number(amount.value) <= 0) return '请填写大于零的金额，最多两位小数。'
  if (Number(amount.value) > Number(origin.value.balance)) return '转出账户余额不足，请减少金额。'
  return ''
})
const money = (value: number) => '¥' + value.toFixed(2)
const after = (balance: number, direction: number) =>
  money((Math.round(balance * 100) + direction * Math.round(Number(amount.value) * 100)) / 100)
function create() {
  if (prompt.value || !options.value) return
  save({
    number: number.value, time: date.value, total: Number(amount.value),
    frame: options.value.frame, user: options.value.user, examine: 0, file: '[]',
    allotInfoList: [{ account: from.value, tat: to.value, money: Number(amount.value), settle: '', data: '' }]
  })
}
function another() {
  from.value = to.value = amount.value = saved.value = ''
  number.value = generateBillNumber('ZZD')
  date.value = today()
  load()
}
</script>

<template>
  <section class="transfer-preview">
    <el-alert v-if="error" type="error" :closable="false" :title="error" />
    <el-alert v-else type="info" :closable="false" title="用于自己账户之间的调账。保存不扣款，审核后才更新系统余额，不会发起银行转账。" />
    <TransferFormDetail v-if="source" :id="String(source)" />
    <template v-else-if="saved">
      <CashReview :id="saved" @discarded="another" kind="transfer" />
      <el-button @click="another">新建转账单</el-button>
    </template>
    <template v-else>
      <header>
        <h3>转账后，两个账户各剩多少？</h3>
        <label>单据日期<el-date-picker v-model="date" type="date" value-format="YYYY-MM-DD" :clearable="false" /></label>
        <label>转账单号<el-input readonly :title="number" :model-value="number" /></label>
      </header>
      <div v-loading="loading" class="accounts">
        <label>从哪个账户转出
          <el-select-v2 v-model="from" class="cash-account" :options="choices" filterable clearable placeholder="选择转出账户" />
          <span v-if="origin">当前 {{ money(Number(origin.balance)) }} <strong v-if="!prompt">→ 预计 {{ after(Number(origin.balance), -1) }}</strong></span>
        </label>
        <label>转入哪个账户
          <el-select-v2 v-model="to" class="cash-account" :options="choices" filterable clearable placeholder="选择转入账户" />
          <span v-if="destination">当前 {{ money(Number(destination.balance)) }} <strong v-if="!prompt">→ 预计 {{ after(Number(destination.balance), 1) }}</strong></span>
        </label>
        <label>金额（元）<el-input v-model.trim="amount" clearable placeholder="填写金额" inputmode="decimal" /></label>
      </div>
      <footer>
        <span v-if="!loading && !accounts.length">没有可用账户。<el-button link type="primary" @click="load">重新加载</el-button></span>
        <span v-else aria-live="polite">{{ prompt || '以上为试算结果，账户余额未变。' }}</span>
        <el-button @click="from = ''; to = ''; amount = ''">清空试算</el-button>
        <el-button type="primary" :disabled="!!prompt || !date" :loading="loading" @click="create">保存草稿</el-button>
      </footer>
    </template>
  </section>
</template>

<style scoped>
.transfer-preview { padding: clamp(12px, 2vw, 24px); border-radius: 12px; background: white; color: #253551; }
header, footer { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; margin-top: 20px; }
.accounts { display: grid; gap: 20px; grid-template-columns: repeat(auto-fit, minmax(min(250px, 100%), 1fr)); padding: 24px 0; border-bottom: 1px solid #e3e9f1; }
label { display: grid; gap: 8px; font-size: 14px; min-width: 0; }
header label { width: min(316px, 100%); }
span { font-size: 14px; color: #475c76; }
strong { color: #1d4eaf; }
</style>
