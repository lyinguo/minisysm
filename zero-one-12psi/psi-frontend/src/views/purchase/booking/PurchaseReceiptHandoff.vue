<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import PurchaseReceiveDialog from './PurchaseReceiveDialog.vue'

type Receipt = { id: string; number: string }
defineProps<{ orderId: string; disabled: boolean }>()
const receipt = defineModel<Receipt>('receipt')
const router = useRouter()
const receiving = ref(false)
const opening = ref(false)

function created(draft: Receipt) {
  receipt.value = draft
  receiving.value = false
}

async function openReceipt(number: string, id: string) {
  if (opening.value || !id) return
  opening.value = true
  try {
    const failure = await router.push({ path: '/purchase-order-report', query: { number, receipt: id } })
    if (!failure) receiving.value = false
  } catch {
    ElMessage.error('采购单未打开，请按原单号查询，避免重复收货。')
  } finally {
    opening.value = false
  }
}
</script>

<template>
  <div class="receipt-handoff">
    <template v-if="receipt">
      <span>已生成采购单 {{ receipt.number }}</span>
      <el-button type="primary" :disabled="disabled || opening" @click="openReceipt(receipt.number, receipt.id)">
        打开采购单
      </el-button>
    </template>
    <el-button :link="!!receipt" type="primary" :disabled="disabled || opening"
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
