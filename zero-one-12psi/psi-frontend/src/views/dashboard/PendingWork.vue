<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { useRouter } from 'vue-router'
import { ArrowRight } from '@element-plus/icons-vue'
import { useHttp } from '@/plugins/http'
import { usePageRevisit } from '@/composables/usePageRevisit'
import type { NavigationEntry } from '@/utils/workspaceNavigation'
import { taskAction, workQueues, type Result } from './taskTarget'

const props = defineProps<{ entries: NavigationEntry[] }>()
const router = useRouter()
const openDocument = useDocumentNavigation()
const http = useHttp()
const result = ref<Result>()
const failed = ref(false)
const items = computed(() => {
  const allowed = new Set(props.entries.map(entry => entry.path))
  const data = result.value
  return data?.rows?.map(row => ({ row, action: taskAction(row, data.admin, allowed) })) || []
})

let request = 0
async function refresh() {
  const current = ++request
  failed.value = false
  result.value = undefined
  try {
    const response = await http.get<Result>('/basic_information/tasks', { state: 'open', page: 1, size: 4 })
    if (current !== request) return
    if (response.code !== 10000 || !response.data) throw new Error()
    result.value = response.data
  } catch {
    if (current === request) failed.value = true
  }
}
onMounted(refresh)
usePageRevisit(refresh)
</script>

<template>
  <section class="pending-work" aria-label="待跟进">
    <header>
      <h2>待跟进 <span v-if="result">{{ result.total }}</span></h2>
      <el-button link type="primary" @click="router.push({ path: '/work-tasks', query: { state: 'open' } })">
        查看全部<el-icon><ArrowRight /></el-icon>
      </el-button>
    </header>
    <nav v-if="result?.queues" aria-label="按业务查看待办">
      <button v-for="q in workQueues" :key="q.id" type="button" :class="{ late: q.id === 'overdue' && result.queues[q.id] }"
        @click="router.push({ path: '/work-tasks', query: {state: q.id} })">
        <span>{{ q.label }}</span><b>{{ result.queues[q.id] || 0 }}</b>
      </button>
    </nav>
    <p v-if="failed" role="alert">
      暂时无法加载任务
      <el-button link type="primary" @click="refresh">重试</el-button>
    </p>
    <el-skeleton v-else-if="!result" animated :rows="2" />
    <p v-else-if="!items.length">暂无待跟进事项</p>
    <ul v-else>
      <li v-for="{ row, action } in items" :key="row.kind + row.id">
        <strong>{{ row.category }}</strong>
        <span class="partner" :title="row.title">{{ row.title !== row.category ? row.title : '' }}</span>
        <span class="number">{{ row.code }}</span>
        <span v-if="result.admin" class="owner" :title="row.ownerName">{{ row.ownerName }}</span>
        <span class="stage">{{ row.stage }}<small v-if="row.overdue || row.urgent" class="priority">{{ row.overdue ? '跟进已逾期' : '优先处理' }}</small></span>
        <el-button type="primary" plain @click="openDocument(action.target, refresh)">{{ action.label }}</el-button>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.pending-work {
  container-type: inline-size;
  padding: 6px 20px;
  background: var(--el-bg-color);
  border: 1px solid var(--psi-border);
  border-radius: 14px;
  box-shadow: var(--psi-shadow);
  font-size: 14px;
}
header, h2 { display: flex; align-items: center; gap: 8px; margin: 0; }
header { justify-content: space-between; padding: 8px 0; }
h2 { font-size: 17px; font-weight: 660; }
h2 span { background: #e3f4f1; color: #12665d; padding: 2px 8px; border-radius: 12px; font-size: 13px; }
nav { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(136px,100%),1fr)); gap:8px; padding:4px 0 12px; }
nav button { border:1px solid var(--psi-border); padding:10px; border-radius:8px; text-align:left; cursor:pointer; background:var(--el-fill-color-lighter); color:var(--el-text-color-regular); }
nav button:hover, nav button:focus-visible { border-color:var(--el-color-primary); color:var(--el-color-primary); }
nav b { display:block; margin-top:5px; font-size:21px; }
nav .late, .priority { display:block; color:var(--el-color-danger); }
ul { padding: 0; list-style: none; margin: 0; }
li {
  display: grid;
  grid-template-columns: 92px 1.2fr 1fr .55fr 96px 90px;
  align-items: center;
  gap: 4px 14px;
  border-top: 1px solid var(--psi-border);
  padding: 10px 0;
}
li > * { min-width: 0; }
li .el-button { grid-column: -2; padding: 0 8px; }
.partner, .owner { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.stage { grid-column: -3; justify-self: end; color: #92530d; font-size: 13px; }
.number, .owner, p { color: var(--psi-muted); font-size: 13px; overflow-wrap: anywhere; }
p { padding: 12px 0; }
@container(max-width: 805px) {
  li { grid-template-columns: 96px 1fr 90px 90px; gap: 4px 8px; }
  .number { grid-area: 2 / 1 / 3 / 3; }
  .owner { display: none; }
  .stage, li .el-button { grid-row: 1 / 3; }
}
@container(max-width: 480px) {
  li { grid-template-columns: 1fr auto; }
  .partner { grid-area: 2 / 1; }
  .stage { grid-area: 1 / 2; }
  .number { grid-area: 3 / 1; }
  li .el-button { grid-area: 2 / 2 / 4 / 3; }
}
</style>
