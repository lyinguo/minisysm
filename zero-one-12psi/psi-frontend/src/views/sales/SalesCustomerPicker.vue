<template>
  <div class="customer-search-container">
    <el-alert v-if="error" :title="error" type="error" :closable="false" />
    <p>请选择制单组织或公共客户。可按客户编号区分同名客户。</p>
    <div class="lookup">
      <el-input v-model="name" clearable placeholder="请输入客户名称" />
      <el-input v-model="number" clearable placeholder="请输入客户编号" />
      <el-button @click="reset">重置</el-button>
    </div>
    <el-table
      :data="visible"
      v-loading="loading"
      @row-click="(row) => emit('search', row)"
      max-height="350"
      empty-text="未找到可选客户，请检查所属组织和搜索条件"
    >
      <el-table-column prop="name" label="客户名称" min-width="155" />
      <el-table-column prop="number" label="客户编号" min-width="130" />
      <el-table-column label="操作" width="80">
        <template #default="{ row }"
          ><el-button link type="primary" @click.stop="emit('search', row)"
            >选用</el-button
          ></template
        >
      </el-table-column>
    </el-table>
    <el-pagination
      v-if="matches.length > size"
      v-model:current-page="page"
      :total="matches.length"
      :page-size="size"
      layout="total, prev, pager, next"
    />
  </div>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Choice } from './salesChoices'
const props = defineProps<{ options: Choice[]; loading: boolean; error: string }>()
const emit = defineEmits<{ search: [choice: Choice] }>()
const name = ref(''),
  number = ref(''),
  page = ref(1),
  size = 10
function reset() {
  name.value = ''
  number.value = ''
}
const matches = computed(() =>
  props.options.filter(
    (row) =>
      row.name.toLowerCase().includes(name.value.trim().toLowerCase()) &&
      (row.number || '').toLowerCase().includes(number.value.trim().toLowerCase())
  )
)
watch([name, number, () => props.options], () => {
  page.value = 1
})
const visible = computed(() => matches.value.slice((page.value - 1) * size, page.value * size))
</script>
<style scoped>
.lookup {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}
.el-pagination {
  margin-top: 12px;
  justify-content: flex-end;
}
p {
  margin-top: 0;
}
</style>
