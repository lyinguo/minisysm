<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, Tickets } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { documentTask, taskGroups } from '@/utils/documentTasks'
import type { NavigationEntry } from '@/utils/workspaceNavigation'

const props = defineProps<{ entries: NavigationEntry[] }>()
const router = useRouter()
const documents = computed(() => props.entries.flatMap(entry => {
  const task = documentTask(entry.path)
  return task ? [{ ...task, path: entry.path }] : []
}))
const groups = computed(() => taskGroups.filter(group => documents.value.some(item => item.group === group)))
const chosen = ref<string>()
const active = computed(() => groups.value.find(group => group === chosen.value) || groups.value[0])
const current = computed(() => documents.value.filter(item => item.group === active.value))
</script>

<template>
  <section v-if="current.length" class="document-shortcuts" aria-label="查找并处理已保存的单据">
    <header>
      <h2><el-icon><Tickets /></el-icon>查单与处理</h2>
      <div v-if="groups.length > 1" role="group" aria-label="按业务查看单据">
        <button v-for="group in groups" :key="group" type="button" :aria-pressed="group === active"
          @click="chosen = group">{{ group }}</button>
      </div>
    </header>
    <div class="shortcuts">
      <button v-for="item in current" :key="item.path" type="button" @click="router.push(item.path)">
        <span><strong>{{ item.name }}</strong><small>{{ item.purpose }}</small></span>
        <el-icon><ArrowRight /></el-icon>
      </button>
    </div>
  </section>
</template>

<style scoped>
.document-shortcuts {
  container-type: inline-size;
  padding: 16px 20px;
  background: var(--el-bg-color);
  border: 1px solid var(--psi-border);
  border-radius: 14px;
  box-shadow: var(--psi-shadow);
}
header, h2, header div, .shortcuts button { display: flex; gap: 8px; align-items: center; }
header { justify-content: space-between; flex-wrap: wrap; margin-bottom: 12px; }
h2 { margin: 0; font-size: 17px; font-weight: 650; }
.el-icon { color: var(--psi-accent); }
button { font-size: 14px; color: var(--psi-ink); background: transparent; border: 0; cursor: pointer; }
header div { flex-wrap: wrap; padding: 3px; gap: 2px; background: var(--el-fill-color-light); border-radius: 9px; }
header button { padding: 6px 15px; border-radius: 7px; }
header button[aria-pressed=true] { background: var(--psi-accent); color: white; font-weight: 600; }
.shortcuts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.shortcuts button {
  text-align: left;
  padding: 11px 15px;
  border: 1px solid var(--psi-border);
  border-radius: 10px;
  justify-content: space-between;
}
.shortcuts button:hover { border-color: var(--psi-accent); background: var(--el-color-primary-light-9); }
strong { font-weight: 610; }
small { display: block; font-size: 13px; margin-top: 3px; color: var(--el-text-color-regular); }
@container(max-width:560px) {
  header div { width: 100%; }
  header button { flex: 1; padding: 8px 3px; }
  .shortcuts { grid-template-columns: minmax(0, 1fr); gap: 6px; }
  .shortcuts button { padding: 10px; }
  .shortcuts span { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; }
  small { margin: 0; }
}
</style>
