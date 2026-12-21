<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { TransferAPI } from '@/apis/finance'

const props = defineProps<{ id: string }>()
type Entry = { account: string; tat: string; money: number; settle?: string; data?: string }
type Bill = { id: string; number: string; time: string; total: number; data?: string; allotInfoDTOList?: Entry[] }
const bill = ref<Bill>()
const loading = ref(false)
async function load() {
  loading.value = true
  try {
    const response = await TransferAPI.detail({ id: props.id })
    if (response?.code !== 10000 || String(response.data?.id) !== props.id) throw new Error()
    bill.value = response.data
  } catch { bill.value = undefined }
  finally { loading.value = false }
}
onMounted(load)
</script>

<template>
  <div v-loading="loading" class="transfer-lines">
    <template v-if="bill">
      <h3>{{ bill.number }} · {{ bill.time }} · ¥{{ bill.total }}</h3>
      <p>以下为原单信息，实际转账请核对两个账户的流水。</p>
      <el-table :data="bill.allotInfoDTOList || []" empty-text="这张单据没有可查看的明细">
        <!-- The legacy detail API returns source in tat and destination in account. -->
        <el-table-column prop="tat" label="转出账户" min-width="145" />
        <el-table-column prop="account" label="转入账户" min-width="145" />
        <el-table-column prop="money" label="金额（元）" align="right" min-width="110" />
        <el-table-column prop="settle" label="结算号" min-width="110" />
        <el-table-column prop="data" label="备注" min-width="110" />
      </el-table>
      <p v-if="bill.data">{{ bill.data }}</p>
    </template>
    <p v-else-if="!loading">未能读取原单。<el-button link type="primary" @click="load">重试</el-button></p>
  </div>
</template>
<style scoped>
.transfer-lines { min-height: 120px; overflow-wrap: anywhere; }
</style>
