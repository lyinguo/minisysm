<template>
  <div class="quick-lookup" role="search" :aria-label="label + '查询'">
    <el-input
      v-model="keyword" clearable :aria-label="label" :placeholder="'请输入' + label"
      @keydown.enter="submit"
    />
    <el-input
      v-if="secondLabel" v-model="secondary" clearable :aria-label="secondLabel"
      :placeholder="'请输入' + secondLabel" @keydown.enter="submit"
    />
    <el-button type="primary" :icon="Search" @click="emit('search')">搜索</el-button>
    <el-button link type="primary" @click="emit('reset')">重置</el-button>
  </div>
</template>

<script setup lang="ts">
import { Search } from '@element-plus/icons-vue'

defineProps<{ label: string; secondLabel?: string }>()
const keyword = defineModel<string>()
const secondary = defineModel<string>('secondary')
const emit = defineEmits<{ search: []; reset: [] }>()

function submit(event: Event) {
  if (event instanceof KeyboardEvent && event.isComposing) return
  event.preventDefault()
  emit('search')
}
</script>

<style scoped>
.quick-lookup {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  max-width: 100%;
  flex-wrap: wrap;
}
.quick-lookup :deep(.el-input) {
  width: clamp(144px, 14vw, 210px);
}
.quick-lookup :deep(.el-button) {
  margin-left: 0;
}
</style>
