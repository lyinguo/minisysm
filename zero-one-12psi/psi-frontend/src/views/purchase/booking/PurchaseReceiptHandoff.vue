<script setup lang="ts">
defineProps<{ receipt?: { id: string; number: string }; disabled: boolean }>()
const emit = defineEmits<{ open: [id: string]; receive: [] }>()
</script>

<template>
  <div class="receipt-handoff">
    <template v-if="receipt">
      <span>已生成采购单 {{ receipt.number }}</span>
      <el-button type="primary" :disabled="disabled" @click="emit('open', receipt.id)">
        打开采购单
      </el-button>
    </template>
    <el-button :link="!!receipt" type="primary" :disabled="disabled"
      @click="emit('receive')">收货及入库进度</el-button>
  </div>
</template>

<style scoped>
.receipt-handoff { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; min-width: 0; }
.receipt-handoff .el-button { margin: 0; }
span { color: var(--el-color-success-dark-2); font-size: 13px; }
</style>
