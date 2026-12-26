<script setup lang="ts">
import { Plus } from '@element-plus/icons-vue'
defineProps<{ purchase?: boolean; disabled?: boolean; loading?: boolean }>()
defineEmits<{ add: [] }>()
</script>

<template>
  <div class="order-items-empty">
    <span v-if="loading" role="status">正在读取订单…</span>
    <el-button
      v-else
      :icon="Plus"
      type="primary"
      :disabled="disabled"
      @click="$emit('add')"
      >添加商品</el-button
    >
    <span v-if="!loading">{{
      purchase
        ? '可多选，同一供应商的商品会合并为一张订单。'
        : '可按名称、编号或条码搜索，一次选择多种商品。'
    }}</span>
  </div>
</template>

<style scoped>
.order-items-empty {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 14px;
  border: 1px dashed var(--el-border-color);
  border-radius: 8px;
  background: var(--el-fill-color-lighter);
  padding: 14px;
  color: var(--el-text-color-regular);
  font-size: 13px;
  line-height: 1.6;
}
.el-button {
  padding: 0 20px;
  height: 36px;
}
</style>
