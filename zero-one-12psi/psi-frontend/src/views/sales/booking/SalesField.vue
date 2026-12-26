<script setup lang="ts">
import { useId } from 'vue'

defineProps<{ message?: string; tag?: 'div' | 'label' }>()
const description = useId()
</script>

<template>
  <component :is="tag || 'div'" :class="{ 'field-error': !!message }"
    :tabindex="message ? -1 : undefined" :aria-invalid="message ? 'true' : undefined"
    :aria-describedby="message ? description : undefined">
    <slot />
    <small v-if="message" :id="description" class="field-message">{{ message }}</small>
  </component>
</template>

<style scoped>
.field-error { scroll-margin-block: 32px; }
.field-message {
  display: block;
  color: var(--el-color-danger-dark-2);
  font-size: 12px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}
.field-error :deep(.el-input__wrapper),
.field-error :deep(.el-textarea__inner),
.field-error :deep(.el-select__wrapper),
.field-error :deep(.el-select-v2__wrapper) {
  background: var(--el-color-danger-light-9);
  box-shadow: 0 0 0 1px var(--el-color-danger) inset;
}
</style>
