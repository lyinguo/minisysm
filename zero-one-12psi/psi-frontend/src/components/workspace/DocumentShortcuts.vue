<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { documentTask } from '@/utils/documentTasks'
import { actionsFor, areas, type Area } from '@/utils/workspaceActions'
import type { NavigationEntry } from '@/utils/workspaceNavigation'

const props = defineProps<{ entries: NavigationEntry[] }>()
const router = useRouter()
const actions = computed(() => actionsFor(new Set(props.entries.map(item => item.path))))
const documents = computed(() => props.entries.flatMap(entry => {
  const task = documentTask(entry.path)
  return task ? [{ ...task, path: entry.path }] : []
}))
const groups = computed(() => areas.filter(area =>
  actions.value.some(item => item.area === area) || documents.value.some(item => item.group === area)))
const chosen = ref<Area>()
const active = computed(() => groups.value.find(group => group === chosen.value) || groups.value[0])
const current = computed(() => actions.value.filter(item => item.area === active.value))
const registers = computed(() => documents.value.filter(item => item.group === active.value))
</script>

<template>
  <section v-if="groups.length" class="document-shortcuts" aria-label="办理业务">
    <header>
      <h2>要办什么业务？</h2>
      <div v-if="groups.length > 1" role="group" aria-label="选择业务">
        <button v-for="group in groups" :key="group" type="button" :aria-pressed="group === active"
          @click="chosen = group">{{ group }}</button>
      </div>
    </header>
    <div v-if="current.length" class="start-actions">
      <button v-for="item in current" :key="item.path" type="button" @click="router.push(item.path)">
        <strong>{{ item.title }}<el-icon><ArrowRight /></el-icon></strong>
        <span>{{ item.hint }}</span>
      </button>
    </div>
    <div v-if="registers.length" class="shortcuts">
      <b>继续处理已有单据</b>
      <button v-for="item in registers" :key="item.path" type="button" :title="item.purpose"
        @click="router.push(item.path)">{{ item.name }}</button>
    </div>
  </section>
</template>

<style scoped>
.document-shortcuts {
  container-type: inline-size;
  padding: 18px 20px;
  background: var(--el-bg-color);
  border: 1px solid var(--psi-border);
  border-radius: 14px;
  box-shadow: var(--psi-shadow);
}
header, header div, .shortcuts, strong { display: flex; gap: 8px; align-items: center; }
header, strong { justify-content: space-between; }
header { flex-wrap: wrap; margin-bottom: 14px; }
h2 { margin: 0; font-size: 18px; font-weight: 650; }
.el-icon { color: var(--psi-accent); }
button { font-size: 14px; color: var(--psi-ink); background: transparent; border: 0; cursor: pointer; }
header div { gap: 3px; padding: 3px; background: #f1f5f7; border-radius: 9px; }
header button { padding: 7px 15px; border-radius: 7px; }
header button[aria-pressed=true] { background: var(--psi-accent); color: white; font-weight: 600; }
.start-actions { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,172px),1fr)); gap: 10px; }
.start-actions button {
  text-align: left; padding: 14px; border: 1px solid var(--psi-border); border-radius: 10px;
  display: flex; flex-direction: column; gap: 6px;
}
.start-actions button:is(:focus-visible,:hover) { border-color: var(--psi-accent); background: #effbf8; }
strong { width: 100%; font-size: 15px; }
.start-actions span { font-size: 13px; line-height: 1.6; color: #51667a; }
.shortcuts { flex-wrap: wrap; margin-top: 14px; gap: 6px 12px; font-size: 13px; }
.shortcuts b { font-weight: 500; color: #52667a; }
.shortcuts button { color: #086d67; background: #edf7f6; padding: 6px 10px; border-radius: 6px; }
.shortcuts button:hover { text-decoration: underline; }
@container(max-width: 660px) {
  header div { width: 100%; }
  header button { flex: 1; padding: 8px 0; font-size: 13px; }
  .start-actions { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .start-actions button { padding: 10px; }
  .start-actions button:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .shortcuts { gap: 6px; }
  .shortcuts b { width: 100%; }
}
@container(max-width: 370px) {
  .start-actions { grid-template-columns: 1fr; gap: 6px; }
  .start-actions button { padding: 8px 10px; gap: 2px; }
  header div { display: grid; grid-template-columns: repeat(3,1fr); }
}
</style>
