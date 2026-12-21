<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { loadAccountOptions, type AccountOption } from '@/apis/finance/masterData'
import { generateBillNumber } from '@/utils/billNumber'
import TransferFormDetail from './transferFormDetail.vue'

defineProps<{ source?: string | number | null }>()
const number = generateBillNumber('ZZD')
const accounts = ref<AccountOption[]>([])
const loading = ref(false)
const from = ref('')
const to = ref('')
const amount = ref('')
const find = (id: string) => accounts.value.find(item => item.id === id)
const origin = computed(() => find(from.value))
const destination = computed(() => find(to.value))
const prompt = computed(() => {
  if (!origin.value || !destination.value) return '先选转出和转入账户，再填写金额。'
  if (from.value === to.value) return '请选择两个不同的账户。'
  if (!/^\d{1,10}(?:\.\d{1,2})?$/.test(amount.value) || Number(amount.value) <= 0) return '请填写大于零的金额，最多两位小数。'
  if (Number(amount.value) > origin.value.账户余额) return '转出账户余额不足，请减少金额。'
  return ''
})
const money = (value: number) => '¥' + value.toFixed(2)
const after = (balance: number, direction: number) =>
  money((Math.round(balance * 100) + direction * Math.round(Number(amount.value) * 100)) / 100)
async function load() {
  loading.value = true
  try { accounts.value = await loadAccountOptions() }
  catch { accounts.value = [] }
  finally { loading.value = false }
}
onMounted(load)
</script>

<template>
  <section class="transfer-preview">
    <el-alert type="warning" :closable="false" show-icon
      title="正式转账已暂停。旧单可能重复扣款，请先核对两边的账户流水。这里仅供试算，不会转钱或保存单据。" />
    <TransferFormDetail v-if="source" :id="String(source)" />
    <template v-else>
      <header>
        <h3>转账后，两个账户各剩多少？</h3>
        <label>试算编号<el-input readonly :title="number" :model-value="number" /></label>
      </header>
      <div v-loading="loading" class="accounts">
        <label>从哪个账户转出
          <el-select v-model="from" filterable clearable placeholder="选择转出账户">
            <el-option v-for="item in accounts" :key="item.id" :disabled="to === item.id" :value="item.id"
              :label="item.账户名称 + ' · ' + item.账户编号" />
          </el-select>
          <span v-if="origin">当前 {{ money(origin.账户余额) }} <strong v-if="!prompt">→ 预计 {{ after(origin.账户余额, -1) }}</strong></span>
        </label>
        <label>转入哪个账户
          <el-select v-model="to" filterable clearable placeholder="选择转入账户">
            <el-option v-for="item in accounts" :key="item.id" :disabled="from === item.id" :value="item.id"
              :label="item.账户名称 + ' · ' + item.账户编号" />
          </el-select>
          <span v-if="destination">当前 {{ money(destination.账户余额) }} <strong v-if="!prompt">→ 预计 {{ after(destination.账户余额, 1) }}</strong></span>
        </label>
        <label>金额（元）<el-input v-model.trim="amount" clearable placeholder="填写试算金额" inputmode="decimal" /></label>
      </div>
      <footer>
        <span v-if="!loading && !accounts.length">没有可用账户。<el-button link type="primary" @click="load">重新加载</el-button></span>
        <span v-else aria-live="polite">{{ prompt || '以上为试算结果，账户余额未变。' }}</span>
        <el-button @click="from = ''; to = ''; amount = ''">清空试算</el-button>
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
