<script setup lang="ts">
import { computed } from 'vue'
import { registerValue, stageTone, type Column } from './registerColumns'

const props = defineProps<{ columns: Column[]; summaryWidth: number }>()
const summary = computed(() => props.columns.filter(col =>
  col === props.columns[0] || col.type === 'stage' || col.type === 'number' || col.prop === 'actual' || col.prop === 'realAmount'
))
const visible = computed(() =>
  props.summaryWidth ? props.columns.filter(col => !summary.value.includes(col)) : props.columns
)
</script>

<template>
  <el-table-column v-if="summaryWidth" class-name="compact-document" label="往来单位与单据" :width="summaryWidth">
    <template #default="{ row }">
      <div class="document-brief">
        <template v-for="col in summary" :key="col.prop">
          <span v-if="col.type === 'stage'" class="stage" :class="stageTone(row[col.prop])">{{ row[col.prop] || '—' }}</span>
          <small v-else-if="col.type === 'number'" class="register-number">{{ row[col.prop] }}</small>
          <span v-else-if="col.type === 'amount'">实际金额 {{ registerValue(col, row[col.prop]) }}</span>
          <strong v-else>{{ registerValue(col, row[col.prop]) }}</strong>
        </template>
      </div>
    </template>
  </el-table-column>
  <el-table-column v-for="col in visible" :key="col.prop" :prop="col.prop" :label="col.label"
    :width="col.width" :sortable="col.sortable" :align="col.type === 'amount' ? 'right' : 'center'"
    show-overflow-tooltip>
    <template #default="{ row }">
      <span v-if="col.type === 'stage'" class="stage" :class="stageTone(row[col.prop])">{{ row[col.prop] || '—' }}</span>
      <span v-else :class="{ 'register-number': col.type === 'number' }"
        :title="col.type === 'date' ? row[col.prop] : undefined">{{ registerValue(col, row[col.prop]) }}</span>
    </template>
  </el-table-column>
</template>

<style scoped>
.document-brief { display: flex; gap: 3px 5px; flex-wrap: wrap; font-size: 12px; }
.document-brief strong, .document-brief small { flex-basis: 100%; }
.document-brief small { color: var(--psi-muted); line-height: 16px; font-size: 11px; }
.document-brief .stage { padding: 0 5px; font-size: 12px; }
</style>
