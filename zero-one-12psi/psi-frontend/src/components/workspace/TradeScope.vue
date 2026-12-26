<template>
  <section v-if="rows.length || selected" class="trade-scope" aria-label="新单制单组织">
    <strong>新单制单组织</strong>
    <el-select v-model="choice" filterable aria-label="切换制单组织" @change="switchFrame">
      <el-option v-for="r in ranked" :key="r.id" :value="r.id" :label="r.name">
        {{ r.name }} · {{ sales ? r.customers + ' 家客户' : r.suppliers + ' 家供应商' }} ·
        {{ r.warehouses }} 个仓库 · {{ r.stocked }} 种有账面库存
      </el-option>
    </el-select>
    <span v-if="current" :class="{ warn: !partners || !current.warehouses }">
      {{ sales ? '客户' : '供应商' }} {{ partners }} 家 · 仓库 {{ current.warehouses }} 个
      <template v-if="sales"> · 有正库存 {{ current.stocked }} 种</template>
      <template v-if="!partners || !current.warehouses"> · 请切换组织或补充档案</template>
      <template v-else-if="sales && !current.stocked"> · 请先收货入库或调拨</template>
    </span>
    <span v-else class="warn">无法核对当前组织，请恢复默认或重试</span>
    <el-button v-if="current && !current.warehouses" link type="primary" @click="addWarehouse"
      >给该组织添加仓库</el-button
    >
    <el-button v-if="selected" link @click="switchFrame('')">恢复默认</el-button>
  </section>
</template>
<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessageBox } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'
import { useHttp } from '@/plugins/http'
interface Frame {
  id: string
  name: string
  customers: number
  suppliers: number
  warehouses: number
  stocked: number
}
const props = defineProps<{ actor: string; sales: boolean }>()
const http = useHttp()
const router = useRouter()
const route = useRoute()
function addWarehouse() {
  if (!current.value) return
  router.push({
    path: '/warehouse-manage',
    query: { forFrame: current.value.id, from: route.path }
  })
}
const selected =
  sessionStorage.getItem('psi.tradeActor') === props.actor
    ? sessionStorage.getItem('psi.tradeFrame') || ''
    : ''
const rows = ref<Frame[]>([])
const home = ref('')
const choice = ref(selected)
const ranked = computed(() => {
  function rank(row: Frame) {
    const count = props.sales ? row.customers : row.suppliers
    if (!count) return -1
    if (!row.warehouses) return 0
    return props.sales && row.stocked > 0 ? 2 : 1
  }
  return [...rows.value].sort((a, b) => rank(b) - rank(a))
})
const current = computed(() => rows.value.find((r) => r.id === choice.value))
const partners = computed(() => (props.sales ? current.value?.customers : current.value?.suppliers))
onMounted(async () => {
  try {
    const response = await http.get<{ current: string; rows: Frame[] }>(
      '/j3-purchase/purchase-order/supply/frames'
    )
    if (response.code !== 10000 || !response.data?.rows) return
    rows.value = response.data.rows
    home.value = response.data.current
    choice.value = selected || home.value
  } catch {
    rows.value = []
  }
})
async function switchFrame(next: string) {
  choice.value = selected || home.value
  if (next === choice.value) return
  const name = rows.value.find((r) => r.id === next)?.name || '账号默认组织'
  try {
    await ElMessageBox.confirm(
      '切换到“' +
        name +
        '”将重新加载工作台，请先保存各页未提交的内容。原有单据和账号归属保持不变。',
      '切换购销制单组织',
      { confirmButtonText: '切换并重新加载', cancelButtonText: '取消' }
    )
  } catch {
    return
  }
  if (!next || next === home.value) {
    sessionStorage.removeItem('psi.tradeFrame')
    sessionStorage.removeItem('psi.tradeActor')
  } else {
    sessionStorage.setItem('psi.tradeActor', props.actor)
    sessionStorage.setItem('psi.tradeFrame', next)
  }
  window.location.reload()
}
</script>
<style scoped>
.trade-scope {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 12px;
  padding: 8px 20px;
  background: #f1faf8;
  color: #325b5b;
  font-size: 13px;
  border-bottom: 1px solid #dceae7;
}
.trade-scope .el-select {
  width: 180px;
}
.warn {
  color: #995307;
}
@media (max-width: 600px) {
  .trade-scope {
    padding: 6px 10px;
  }
  .trade-scope .el-select {
    width: 145px;
  }
}
</style>
