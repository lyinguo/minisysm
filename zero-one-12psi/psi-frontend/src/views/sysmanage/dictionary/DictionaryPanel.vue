<template>
  <div ref="panel" class="dictionary-panel">
    <el-form class="filters" label-position="top" :aria-label="title + '筛选'" @submit.prevent="emit('search')">
      <slot name="filters" />
      <div class="commands">
        <el-button type="primary" plain :icon="Search" native-type="submit">查询</el-button>
        <el-button @click="emit('reset')">重置</el-button>
      </div>
      <div class="commands tools">
        <el-button type="primary" :icon="Plus" @click="emit('add')">新增{{ title }}</el-button>
        <el-button :icon="Refresh" @click="emit('refresh')">刷新</el-button>
      </div>
    </el-form>
    <el-alert v-if="error" type="error" :closable="false" show-icon>
      {{ title }}加载失败，{{ error }}
      <el-button link type="primary" @click="emit('refresh')">重试</el-button>
    </el-alert>
    <NormalTable
      v-else
      ref="table"
      v-loading="loading"
      :tabdata="page"
      :tabattr="{ 'cell-style': {}, 'header-cell-style': {}, border: false }"
      height="auto"
      min-height="220px"
      :pager-count="5"
      :empty-text="'没有符合条件的' + title"
      @update:tabdata="emit('paginate', $event)"
    >
      <template #columns><slot :compact="compact" /></template>
    </NormalTable>
  </div>
</template>

<script setup lang="ts" generic="Row extends object">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { Plus, Refresh, Search } from '@element-plus/icons-vue'
import NormalTable from '@/components/normaltable/NormalTable.vue'
import type { PageDTO } from '@/components/normaltable/type'
import type { TableInstance } from 'element-plus'

const props = defineProps<{ title: string; page: PageDTO<Row>; loading: boolean; error: string }>()
const emit = defineEmits<{
  search: []
  reset: []
  add: []
  refresh: []
  paginate: [page: PageDTO<Row>]
}>()
const table = ref<{ tableRef?: TableInstance }>()
const panel = ref<HTMLElement>()
const compact = ref(false)
let observer: ResizeObserver | undefined
onMounted(() => {
  observer = new ResizeObserver(([entry]) => {
    if (entry.contentRect.width) compact.value = entry.contentRect.width < 690
  })
  observer.observe(panel.value!)
})
onUnmounted(() => observer?.disconnect())
watch(() => props.page, () => table.value?.tableRef?.setScrollTop(0), { flush: 'post' })
</script>

<style scoped>
.dictionary-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  container-type: inline-size;
}
.filters {
  flex: none;
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 12px;
  padding: 16px 0 18px;
}
.filters :deep(.el-form-item) { flex: 1 1 140px; max-width: 232px; margin: 0; min-width: 0; }
.filters :deep(.el-form-item__label) { line-height: 20px; margin-bottom: 6px; font-size: 13px; }
.commands { display: flex; gap: 8px; }
.commands .el-button { margin: 0; }
.tools { margin-left: auto; }
.dictionary-panel :deep(.table-container) { min-width: 0; }
.dictionary-panel :deep(.table-footer) { flex: none; border: none; justify-content: flex-end; }
.dictionary-panel :deep(.el-pagination) { padding-top: 14px; }
.dictionary-panel :deep(.el-table .cell) { white-space: normal; overflow-wrap: anywhere; word-break: normal; }
.dictionary-panel :deep(.el-loading-fade-leave-active) { pointer-events: none; }
.dictionary-panel :deep(.row-name) { font-weight: 600; color: #263850; }
.dictionary-panel :deep(.row-code) { font-family: Consolas, monospace; color: #405674; }
.dictionary-panel :deep(.row-actions) { display: flex; align-items: center; justify-content: center; white-space: nowrap; }
.dictionary-panel :deep(.row-meta) { color: #586b84; font-size: 12px; margin: 2px 0 0; }
@container (max-width: 689px) {
  .dictionary-panel :deep(.row-actions) { flex-direction: column; gap: 6px; }
  .dictionary-panel :deep(.row-actions .el-button) { margin: 0; }
}
@container (max-width: 850px) {
  .filters :deep(.el-form-item) { flex: 1 1 27%; max-width: none; }
  .commands { flex-shrink: 0; }
  .commands .el-button { padding-inline: 10px; }
}
@container (max-width: 520px) {
  .filters { gap: 8px; padding-block: 10px; }
  .filters :deep(.el-form-item) { flex-basis: 40%; }
  .dictionary-panel :deep(.el-pagination) { justify-content: flex-start; }
  .tools { margin-left: 0; }
}
</style>
