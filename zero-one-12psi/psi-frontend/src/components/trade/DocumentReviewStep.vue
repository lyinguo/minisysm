<script setup lang="ts">
import TradeProgress from '@/components/trade/TradeProgress.vue'
defineProps<{
  purchase?: boolean
  checked: boolean
  approved: boolean
  settled?: boolean
  confirmed?: boolean
  dirty: boolean
  busy: boolean
}>()
defineEmits<{ save: [], check: [], audit: [] }>()
</script>

<template>
  <TradeProgress :steps="['保存草稿','核对明细',purchase ? '审核入库' : '审核出库',purchase ? '结清货款' : '收齐货款']"
    :done="dirty ? 0 : approved && confirmed !== false ? (settled ? 4 : 3) : checked || approved ? 2 : 1" />
  <section class="review-step" aria-label="单据处理" aria-live="polite">
    <template v-if="approved">
      <slot name="posted" />
    </template>
    <template v-else>
      <div class="step-copy">
        <template v-if="checked">
          <strong>已核对</strong>
          <span>{{ purchase ? '审核后入库，登记实付和应付。' : '审核后出库，登记实收和应收。' }}如需修改，请先反核对。</span>
        </template>
        <template v-else-if="dirty">
          <strong>修改未保存</strong>
          <span>请先保存修改，再核对本单。</span>
        </template>
        <template v-else>
          <strong>草稿待核对</strong>
          <span>请核实商品、{{ purchase ? '入库仓库、到货数量和付款金额' : '出库仓库、发货数量和收款金额' }}。核对后还需审核。</span>
        </template>
      </div>
      <el-button v-if="!checked && dirty" type="primary" :disabled="busy" @click="$emit('save')">保存修改</el-button>
      <el-button :type="checked || dirty ? 'default' : 'primary'" :disabled="busy || dirty" @click="$emit('check')">
        {{ checked ? '反核对' : '核对' }}
      </el-button>
      <el-button v-if="checked" type="primary" :disabled="busy || dirty" @click="$emit('audit')">审核</el-button>
    </template>
    <slot />
  </section>
</template>

<style scoped>
.review-step, .step-copy {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}
.review-step {
  padding: 12px 16px;
  margin-bottom: 10px;
  border-radius: 8px;
  background: var(--el-color-primary-light-9);
  color: var(--el-text-color-regular);
  line-height: 1.6;
}
.step-copy { flex: 1 1 320px; }
.review-step :deep(strong) { color: var(--el-text-color-primary); }
.review-step :deep(.el-button + .el-button) { margin-left: 0; }
</style>
