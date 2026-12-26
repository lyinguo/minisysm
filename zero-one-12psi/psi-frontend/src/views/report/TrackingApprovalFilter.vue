<template>
  <div class="tracking-scope">
    <el-radio-group :model-value="scope" aria-label="审核状态" @change="choose">
      <el-radio-button value="approved">已审核</el-radio-button>
      <el-radio-button value="draft">未审核</el-radio-button>
      <el-radio-button value="all">全部计划</el-radio-button>
    </el-radio-group>
    <span v-if="scope === 'approved'">只看已审核订单，查看{{ action }}进度。</span>
    <span v-else>未审核订单仅供计划参考，审核后才能办理{{ action }}。</span>
  </div>
</template>

<script setup lang="ts">
import type { ApprovalScope } from './orderTracking'

defineProps<{ scope: ApprovalScope; action: '入库' | '出库' }>()
const emit = defineEmits<{ change: [scope: ApprovalScope] }>()
function choose(value: unknown) {
  if (value === 'approved' || value === 'draft' || value === 'all') emit('change', value)
}
</script>

<style scoped>
.tracking-scope {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 16px;
  margin: 12px 0;
  color: var(--el-text-color-regular);
  font-size: 14px;
}
</style>
