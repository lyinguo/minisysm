<template>
  <section class="period area" v-loading="busy">
    <h2>结账管理</h2>
    <p v-if="failed" role="alert">无法确认结账日期，请刷新后再操作。</p>
    <p v-else-if="ready" class="cutoff">{{ latest ? '已结账至 ' + latest + '（含当天）' : '暂无结账记录' }}</p>
    <p>结账前先核对库存、账户和往来。结账后，该日期及以前的收发货和资金入账会受限。反结账只撤销最近一期。</p>
    <div class="layout">
      <el-date-picker v-model="settleDate" placeholder="选择结账截止日" value-format="YYYY-MM-DD"
        type="date" :disabled-date="disabledDate" :disabled="busy || !ready" />
      <el-button type="primary" :disabled="busy || !ready || !valid" @click="change(false)">结账</el-button>
      <el-button :disabled="busy || !ready || !latest" @click="change(true)">反结账</el-button>
      <el-button :disabled="busy" @click="refresh">刷新</el-button>
    </div>
    <el-table :data="view" border empty-text="暂无记录">
      <el-table-column prop="date" label="结账截止日" min-width="140" />
      <el-table-column prop="time" label="操作时间" min-width="178" />
      <el-table-column prop="user" label="操作人" min-width="145" />
    </el-table>
    <el-pagination v-if="rows.length > size" v-model:current-page="page" :total="rows.length"
      :page-size="size" layout="total,prev,pager,next" />
  </section>
</template>

<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { queryPeriods, savePeriod, deletePeriod } from '@/apis/advancedSettings/period'
import type { PeriodRecordVO } from '@/apis/advancedSettings/period/type'

const rows = ref<PeriodRecordVO[]>([])
const settleDate = ref('')
const busy = ref(false)
const failed = ref(false)
const ready = ref(false)
const size = 20
const page = ref(1)
const latest = computed(() => rows.value[0]?.date || '')
const view = computed(() => rows.value.slice((page.value - 1) * size, page.value * size))
function day(d: Date) {
  return [d.getFullYear(), String(d.getMonth()+1).padStart(2,'0'), String(d.getDate()).padStart(2,'0')].join('-')
}
const disabledDate = (d: Date) => day(d) > day(new Date()) || day(d) <= latest.value
const valid = computed(() => settleDate.value && settleDate.value > latest.value && settleDate.value <= day(new Date()))

// The legacy service pages by random IDs but reverses the maximum date.
async function read() {
  const all: PeriodRecordVO[] = []
  let count = 0
  for (let i = 1; ; i++) {
    const res = await queryPeriods({ pageIndex: i, pageSize: 100 })
    if (res.state !== 'success' || !Array.isArray(res.info) || !Number.isSafeInteger(res.count)) throw new Error()
    if (i === 1) count = Number(res.count)
    if (count !== res.count || count < 0 || (count > all.length && !res.info.length)) throw new Error()
    all.push(...res.info)
    if (all.length >= count) break
  }
  if (all.length !== count || all.some(row => !row.date || !/^\d{4}-\d{2}-\d{2}$/.test(row.date))
    || new Set(all.map(row => row.date)).size !== count) throw new Error()
  rows.value = all.sort((a,b) => b.date!.localeCompare(a.date!))
  page.value = 1
  failed.value = false
  ready.value = true
}
function unavailable() {
  ready.value = false
  failed.value = true
  rows.value = []
}
async function refresh() {
  if (busy.value) return
  busy.value = true
  try { await read() } catch { unavailable() } finally { busy.value = false }
}
async function change(reverse: boolean) {
  if (busy.value || !ready.value || (reverse ? !latest.value : !valid.value)) return
  const before = latest.value
  const date = reverse ? before : settleDate.value
  const action = reverse ? '反结账' : '结账'
  busy.value = true
  try {
    const prompt = reverse ? '将撤销截止 ' + date + ' 的最近一期结账。请先确认本期没有其他人在处理。'
      : '将锁定 ' + date + ' 及以前的业务日期。请确认本期单据、库存和往来已核对。'
    try {
      await ElMessageBox.confirm(prompt, action, { confirmButtonText: '确认' + action, cancelButtonText: '取消', type: 'warning' })
    } catch { return }
    await read()
    if (before !== latest.value) return ElMessage.warning('结账记录已变化，请核对最新日期后重试')
    const res = reverse ? await deletePeriod() : await savePeriod({ data: date })
    await read()
    if (res.code !== 10000 || (reverse ? latest.value >= before : latest.value !== date)) {
      ElMessage.warning('未能确认' + action + '结果，请核对最新记录')
      return
    }
    settleDate.value = ''
    ElMessage.success(action + '成功')
  } catch {
    unavailable()
    ElMessage.warning('请刷新核实结账结果，勿重复提交')
  } finally { busy.value = false }
}
onMounted(refresh)
</script>

<style scoped>
.period { padding: 20px; overflow: auto; }
h2 { margin: 0; font-size: 20px; }
p { line-height: 1.65; margin: 8px 0; color: var(--el-text-color-regular); }
.cutoff { color: var(--el-color-primary); font-weight: 600; }
.layout { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin: 16px 0; }
.layout .el-button { margin: 0; }
.el-pagination { margin-top: 16px; }
</style>

