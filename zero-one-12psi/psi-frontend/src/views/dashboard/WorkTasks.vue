<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { ElMessage } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import { useHttp } from '@/plugins/http'
import { useTabMemory } from '@/composables/useTabMemory'
import { usePageRevisit } from '@/composables/usePageRevisit'

import { source, taskLabel, workQueues, type Person, type Result, type Task } from './taskTarget'

const groups = [
  { name: '基础资料', types: { supplier: '供应商', customer: '客户', warehouse: '仓库', account: '资金账户' } },
  { name: '采购', types: { bor: '采购订单', buy: '采购单', bre: '采购退货单' } },
  { name: '销售', types: { sor: '销售订单', sell: '销售单', sre: '销售退货单' } },
  { name: '仓库', types: { entry: '其他入库单', extry: '其他出库单', swap: '调拨单', count: '库存盘点' } },
  { name: '资金', types: { imy: '收款单', omy: '付款单', ice: '其他收入单', oce: '其他支出单', bill: '核销单', allot: '转账单' } }
]
const states = [{ id: 'all', label: '全部' }, { id: 'open', label: '待跟进' }, { id: 'followed', label: '已跟进' }, { id: 'closed', label: '已办结' }, ...workQueues]
const route = useRoute()
const openDocument = useDocumentNavigation()
const http = useHttp()
const base = '/basic_information/tasks'
// Keep manual filters only while the plain task tab is open. A link always owns its query.
const manual = route.fullPath === route.path
function createFilters() {
  return {
    owner: ref(''), state: ref('all'), kind: ref(''), keyword: ref(''),
    appliedKeyword: ref(''), page: ref(1)
  }
}
const { owner, state, kind, keyword, appliedKeyword, page } =
  manual ? useTabMemory(createFilters) : createFilters()
const result = ref<Result>()
const busy = ref(false)
const failed = ref(false)
const selected = ref<Task>()
const assigning = ref(false)
const editing = ref(false)
const saving = ref(false)
const target = ref('')
const note = ref('')
const nextDate = ref('')
const urgent = ref(false)
const label = (p: Person) => p.name + '（' + p.login + '） · ' + p.department
const partner = computed(() => ['customer', 'supplier'].includes(selected.value?.kind || ''))
const repeatedCodes = computed(() => {
  const seen = new Set<string>()
  const repeated = new Set<string>()
  for (const row of result.value?.rows || []) {
    const key = row.kind + '/' + row.code
    if (seen.has(key)) repeated.add(key)
    seen.add(key)
  }
  return repeated
})
const owners = computed(() => (result.value?.owners || []).map(p => ({ value: p.id, label: label(p) })))
const recipients = computed(() => owners.value.map(p => ({ ...p, disabled: p.value === selected.value?.ownerId })))
const nextOwner = computed(() => result.value?.owners?.find(p => p.id === target.value))
let version = 0

async function load() {
  const request = ++version
  busy.value = true
  failed.value = false
  try {
    const response = await http.get<Result>(base, {
      owner: owner.value || undefined, kind: kind.value || undefined, keyword: appliedKeyword.value || undefined,
      state: state.value, page: page.value, size: 20
    })
    if (version !== request) return
    if (response.code !== 10000 || !response.data) throw new Error()
    const last = Math.max(1, Math.ceil(response.data.total / 20))
    if (page.value > last) {
      page.value = last
      void load()
      return
    }
    result.value = response.data
  } catch {
    if (version !== request) return
    result.value = undefined
    failed.value = true
  } finally {
    if (version === request) busy.value = false
  }
}
function search() {
  page.value = 1
  appliedKeyword.value = keyword.value.trim()
  void load()
}
function reset(fromLink = false) {
  const query = fromLink ? route.query : {}
  owner.value = typeof query.owner === 'string' ? query.owner : ''
  state.value = states.find(s => s.id === query.state)?.id || 'all'
  const type = query.kind
  kind.value = typeof type === 'string' && groups.some(g => Object.keys(g.types).includes(type)) ? type : ''
  keyword.value = typeof query.keyword === 'string' ? query.keyword.slice(0, 80) : ''
  search()
}
function start(row: Task, transfer: boolean) {
  selected.value = row
  assigning.value = transfer
  target.value = ''
  note.value = transfer ? '' : row.note
  urgent.value = !!row.urgent
  nextDate.value = row.nextDate || ''
  editing.value = true
}
async function save() {
  const row = selected.value
  if (!row || saving.value || (assigning.value ? !nextOwner.value : !note.value.trim())) return
  saving.value = true
  try {
    const response = await http.post<boolean>(base + (assigning.value ? '/assign' : '/follow'), {
      kind: row.kind, id: row.id, ownerId: row.ownerId, stage: row.stage, revision: row.revision,
      ...(assigning.value ? { target: target.value } : { note: note.value.trim(), urgent: urgent.value ? '1' : '0', nextDate: nextDate.value || '' })
    })
    if (response.code !== 10000) throw new Error(response.message)
    editing.value = false
    ElMessage.success(assigning.value ? '任务已转交' : '跟进记录已保存')
    await load()
  } catch (e) {
    ElMessage.error(e instanceof Error && e.message ? e.message : '保存失败，请刷新任务并确认负责人和状态')
  } finally { saving.value = false }
}

onMounted(() => manual ? load() : reset(true))
onBeforeUnmount(() => { version++ })
usePageRevisit(load)
</script>

<template>
  <section class="tasks" aria-label="任务表">
    <header>
      <div>
        <h1>{{ result?.admin ? '全部任务' : '我的任务' }}</h1>
        <p>{{ result?.admin ? '按负责人分配和查看任务。单据进度随业务自动更新。' : '这里只显示分给你的任务。保存跟进记录不会审核或改动单据。' }}</p>
      </div>
      <el-button :icon="Refresh" :loading="busy" @click="load">刷新</el-button>
    </header>
    <div class="panel">
      <div class="filters">
        <el-select-v2 v-if="result?.admin" v-model="owner" :options="owners" clearable filterable aria-label="任务负责人"
          placeholder="全部负责人" style="width: 280px" @change="search" />
        <el-select v-model="kind" clearable aria-label="业务类型" placeholder="全部业务" style="width: 172px" @change="search">
          <el-option-group v-for="group in groups" :key="group.name" :label="group.name">
            <el-option v-for="(name, key) in group.types" :key="key" :label="name" :value="key" />
          </el-option-group>
        </el-select>
        <el-input v-model="keyword" clearable placeholder="搜索名称或编号" aria-label="搜索名称或编号"
          @keyup.enter="search" @clear="search" style="width: 224px" />
        <el-button type="primary" :icon="Search" @click="search">搜索</el-button>
        <el-button @click="reset()">重置</el-button>
      </div>
      <div class="switch">
        <button v-for="item in states" :key="item.id" :aria-pressed="state === item.id"
          @click="state = item.id; search()">{{ item.label }}</button>
        <span v-if="result">共 {{ result.total }} 项</span>
      </div>
      <el-alert v-if="failed" type="warning" :closable="false">
        任务加载失败，请确认账号权限后重试。
        <el-button link type="primary" @click="load">重新加载</el-button>
      </el-alert>
      <div v-else v-loading="busy" class="task-table">
        <div class="grid columns"><span>业务与编号</span><span>任务对象与跟进记录</span><span>负责人 / 组织</span><span>业务状态</span><span>操作</span></div>
        <article v-for="row in result?.rows" :key="row.kind + row.id" class="grid task-row">
          <div>
            <b>{{ row.category }}</b><small>{{ row.code }}</small>
            <small v-if="repeatedCodes.has(row.kind + '/' + row.code)">记录 ID {{ row.id }}</small>
          </div>
          <div><b>{{ row.title }}</b><small v-if="row.note" class="note">{{ row.note }}</small></div>
          <div><b>{{ row.ownerName }}（{{ row.login }}）</b><small>{{ row.department }}</small></div>
          <div><span class="stage">{{ row.stage }}</span>
            <small v-if="row.followed">{{ row.completed ? '已跟进' : '已记录跟进' }}</small>
            <small v-if="row.urgent" class="attention">优先处理</small>
            <small v-if="row.nextDate" :class="{attention: row.overdue || row.dueToday}">
              {{ row.overdue ? '跟进已逾期' : row.dueToday ? '今日跟进' : '下次跟进' }} {{ row.nextDate }}
            </small>
          </div>
          <div class="operations">
            <el-button v-if="row.ownerId === result?.me.id" link type="primary" @click="start(row, false)">跟进</el-button>
            <el-button v-if="result?.admin" link type="primary" @click="start(row, true)">转交</el-button>
            <el-button v-if="result?.admin && source(row)" link type="primary" @click="openDocument(source(row)!, load)">{{ taskLabel(row.stage) }}</el-button>
          </div>
        </article>
        <el-empty v-if="!busy && !result?.rows?.length" description="当前条件下没有任务" :image-size="72" />
      </div>
      <el-pagination v-if="result && result.total > 20" background layout="prev, pager, next"
        :pager-count="5" :total="result.total" :page-size="20" :current-page="page"
        @current-change="page = $event; load()" />
    </div>
    <el-dialog v-model="editing" append-to-body :title="assigning ? '转交任务' : '记录跟进'"
      width="min(480px, 94vw)" :close-on-click-modal="false">
      <div v-if="selected" class="editor">
        <strong>{{ selected.category }} · {{ selected.title }} · {{ selected.code }}</strong>
        <span v-if="partner">档案 ID {{ selected.id }}</span>
        <span>当前负责人 {{ selected.ownerName }}（{{ selected.login }}）</span>
        <template v-if="assigning">
          <el-select-v2 v-model="target" :options="recipients" aria-label="接手人" placeholder="选择接手人" filterable />
          <p>{{ partner ? '将同步修改该档案的负责人和所属组织，未单独转交的购销单据也会随之转交。' : '仅变更这项任务的负责人，原单及制单人保持不变。' }}</p>
        </template>
        <template v-else>
          <el-input v-model="note" type="textarea" :rows="4" maxlength="500" show-word-limit
            placeholder="记录最近一次联系结果和下一步安排" />
          <template v-if="!selected.completed">
            <label for="follow-date">下次跟进（选填）</label>
            <el-date-picker id="follow-date" v-model="nextDate" type="date" value-format="YYYY-MM-DD" placeholder="选择提醒日期" clearable />
            <el-checkbox v-model="urgent">优先处理</el-checkbox>
          </template>
          <p>{{ ['customer','supplier','warehouse','account'].includes(selected.kind)
            ? '设置日期后，届时会重新出现在待跟进列表。' : '记录跟进不会改变单据状态。业务办结前仍在待跟进列表中。' }}</p>
        </template>
      </div>
      <template #footer>
        <el-button :disabled="saving" @click="editing = false">取消</el-button>
        <el-button type="primary" :disabled="assigning ? !nextOwner : !note.trim()" :loading="saving"
          @click="save">{{ assigning ? '确认转交' : '保存跟进' }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.task-row .attention { color: var(--el-color-danger); font-weight: 600; }
.switch { flex-wrap: wrap; }
.tasks { color: #17384a; font-size: 14px; padding: 2px 2px 24px; }
header, .filters, .switch, .operations { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
header { justify-content: space-between; margin: 0 0 20px; }
h1 { margin: 0; font-size: 25px; }
p { color: #516c7d; line-height: 1.65; margin: 6px 0 0; }
.panel { background: white; border: 1px solid #dce6ee; border-radius: 14px; padding: 18px 20px; }
.filters :deep(.el-button), .operations :deep(.el-button) { margin: 0; }
.switch { padding: 18px 0 12px; }
.switch button { border: 0; border-radius: 6px; padding: 7px 12px; background: #f1f5f8; color: #385365; cursor: pointer; }
.switch button[aria-pressed=true] { background: #076e68; color: #fff; }
.switch span { margin-left: auto; color: #597181; }
.task-table { min-height: 180px; }
.grid { display: grid; grid-template-columns: 1fr 1.4fr 1.3fr .72fr 1fr; gap: 16px; align-items: center; padding: 14px; overflow-wrap: anywhere; }
.columns { background: #eef5f6; font-weight: 600; }
.task-row { border-bottom: 1px solid #e6edef; line-height: 1.6; }
.task-row:hover { background: #f8fbfc; }
small { color: #5d7584; display: block; font-size: 13px; margin-top: 3px; }
.note { color: #076e68; white-space: pre-line; }
b { font-weight: 550; }
.stage { display: inline-block; color: #09675e; background: #e0f5ef; border-radius: 6px; padding: 2px 8px; }
.el-pagination { justify-content: center; margin-top: 18px; }
.editor { display: grid; gap: 14px; line-height: 1.6; overflow-wrap: anywhere; }
@media (max-width: 1020px) {
  .columns { display: none; }
  .task-row { grid-template-columns: 1fr 1fr; gap: 10px; padding: 14px 2px; }
  .operations { grid-column: 1 / -1; }
  .panel { padding: 14px; }
}
@media (max-width: 600px) {
  .filters :deep(.el-select), .filters :deep(.el-input) { width: 100% !important; }
  .switch { gap: 6px; }
  .switch button { padding: 6px 8px; }
  .el-pagination { --el-pagination-button-width: 26px; }
}
</style>
