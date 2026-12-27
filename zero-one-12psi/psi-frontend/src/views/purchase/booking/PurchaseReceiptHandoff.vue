<script setup lang="ts">
import { onDeactivated, ref } from 'vue'
import PurchaseReceiveDialog from './PurchaseReceiveDialog.vue'

type Receipt = { id: string; number: string }
defineProps<{ orderId: string; disabled: boolean }>()
const receipt = defineModel<Receipt>('receipt')
const emit = defineEmits<{ open: [id: string] }>()
const receiving = ref(false)
onDeactivated(() => { receiving.value = false })

function created(draft: Receipt) {
  receipt.value = draft
  receiving.value = false
}

function openReceipt(_number: string, id: string) {
  if (!id) return
  receiving.value = false
  emit('open', id)
}
</script>

<template>
  <div class="receipt-handoff">
    <template v-if="receipt">
      <span>已生成采购单 {{ receipt.number }}</span>
      <el-button type="primary" :disabled="disabled" @click="openReceipt(receipt.number, receipt.id)">
        打开采购单
      </el-button>
    </template>
    <el-button :link="!!receipt" type="primary" :disabled="disabled"
      @click="receiving = true">收货及入库进度</el-button>
    <PurchaseReceiveDialog v-if="receiving" v-model:visible="receiving" :order-id="orderId"
      @created="created" @open-draft="openReceipt" />
  </div>
</template>

<style scoped>
.receipt-handoff { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; min-width: 0; }
.receipt-handoff .el-button { margin: 0; }
span { color: var(--el-color-success-dark-2); font-size: 13px; }
</style>
