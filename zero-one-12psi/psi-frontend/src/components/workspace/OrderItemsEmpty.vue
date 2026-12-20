<script setup lang="ts">
import { Plus } from '@element-plus/icons-vue'
defineProps<{ purchase?: boolean; disabled?: boolean; loading?: boolean }>()
defineEmits<{ add: [] }>()
</script>

<template>
  <div class="order-items-empty">
    <svg viewBox="0 0 88 72" width="78" height="64" aria-hidden="true" fill="none">
      <ellipse cx="44" cy="60" rx="38" ry="9" fill="#e1f2ee" />
      <path d="M16 23 44 11l28 12-28 13Z" fill="#93c9c2" />
      <path d="M16 23 44 36v29L16 52Z" fill="#8ed8c6" />
      <path d="M44 36 72 23v29L44 65Z" fill="#36a598" />
      <path d="M16 23 6 31l28 13 10-8Z" fill="#b9eddf" />
      <path d="m44 36 9 8 29-13-10-8Z" fill="#65c5b2" />
      <path d="m16 23 28-12-9-7L7 16Zm56 0L44 11l10-7 28 12Z" fill="#cdf1e8" />
      <path d="m21 42 11 5v5l-11-5Z" fill="#fff" />
    </svg>
    <strong>{{
      loading ? '正在读取订单…' : purchase ? '选择要采购的商品' : '选择要销售的商品'
    }}</strong>
    <p v-if="!loading">
      {{
        purchase
          ? '可一次选择多种商品，同一供应商的商品将合并为一张订单。'
          : '按名称、编号或条码搜索，可一次选择多种商品。'
      }}
    </p>
    <el-button
      v-if="!loading"
      :icon="Plus"
      type="primary"
      :disabled="disabled"
      @click="$emit('add')"
      >添加商品</el-button
    >
  </div>
</template>

<style scoped>
.order-items-empty {
  display: grid;
  place-items: center;
  gap: 7px;
  text-align: center;
  border: 1px dashed #c8dcd9;
  border-radius: 12px;
  background: linear-gradient(105deg, #f7fbfa, #f6fafb);
  padding: 22px 14px;
}
strong {
  font-weight: 600;
  font-size: 15px;
  color: var(--psi-ink);
}
p {
  color: var(--psi-muted);
  font-size: 13px;
  line-height: 1.6;
}
.el-button {
  margin-top: 6px;
  padding: 0 20px;
  height: 36px;
}
@media (max-height: 820px) {
  .order-items-empty {
    padding-block: 14px;
  }
  svg {
    height: 44px;
  }
}
</style>
