<template>
  <el-input
    class="picker-filter"
    :class="{ 'has-selection': selected }"
    :model-value="value"
    :placeholder="placeholder"
    :title="value || placeholder"
    :disabled="disabled"
    readonly
    aria-haspopup="dialog"
    @click.stop="open"
    @keydown.enter.stop.prevent="open"
    @keydown.space.stop.prevent="open"
    @keydown.delete.stop.prevent="clear"
  >
    <template #suffix>
      <button
        v-if="selected && !disabled"
        class="clear-picker"
        type="button"
        :aria-label="clearLabel"
        :title="clearLabel"
        @mousedown.stop.prevent
        @keydown.stop
        @click.stop.prevent="clear"
      >
        <el-icon><Close /></el-icon>
      </button>
      <el-icon v-else aria-hidden="true"><Search /></el-icon>
    </template>
  </el-input>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Close, Search } from '@element-plus/icons-vue'

const props = defineProps<{ placeholder: string; disabled?: boolean }>()
const value = defineModel<string | null>()
const emit = defineEmits<{ open: []; clear: [] }>()
const selected = computed(() => !!value.value)
const clearLabel = computed(() => '清除' + props.placeholder.replace(/^请选择/, ''))

function open() {
  if (!props.disabled) emit('open')
}

// Element Plus 的只读输入框不会渲染内置清除按钮。先清空显示值，再由调用方清除关联 ID。
function clear() {
  if (!selected.value || props.disabled) return
  value.value = ''
  emit('clear')
}
</script>

<style scoped>
.picker-filter:not(.is-disabled) :deep(:is(.el-input__wrapper, .el-input__inner)) {
  cursor: pointer;
}
.picker-filter :deep(.el-input__inner) { text-overflow: ellipsis; }
.picker-filter.has-selection:not(.is-disabled) {
  --el-input-text-color: #23427b;
  --el-input-bg-color: #f3f7ff;
  --el-input-border-color: #a9c2f6;
}
.clear-picker {
  pointer-events: auto;
  display: inline-grid;
  place-items: center;
  width: 22px;
  height: 22px;
  padding: 0;
  margin-left: 6px;
  border: 0;
  border-radius: 50%;
  background: #dce7fc;
  color: #3157a5;
  cursor: pointer;
}
.clear-picker .el-icon { margin: 0; font-size: 15px; }
.clear-picker:hover,
.clear-picker:focus-visible { color: #fff; background: var(--el-color-primary); }
</style>
