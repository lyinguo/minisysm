<script setup lang="ts">
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { computed, ref, watch, onDeactivated } from 'vue'

interface Line {
  orderType?: string
  orderNo?: string
  orderDate?: string
  orgName?: string
  productName?: string
  auxiliaryAttr?: string
  supplierName?: string
  customerName?: string
  warehouse?: string
  quantity?: number
  unit?: string
  unitPrice?: number
  discountAmount?: number
  amount?: number
  taxAmount?: number
  totalAmount?: number
  remark?: string
}
const props = defineProps<{
  kind: '采购' | '销售'
  rows: Line[]
  total: number
  loading: boolean
  page: number
  size: number
}>()
const emit = defineEmits<{ page: [value: number]; size: [value: number] }>()
const selected = ref<Line>()
const open = ref(false)
const partnerLabel = computed(() => props.kind === '采购' ? '供应商' : '客户')
const money = new Intl.NumberFormat('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
const currency = (value?: number) => '¥' + money.format(Number(value) || 0)
const partner = (row: Line) => row.supplierName || row.customerName || '未记录'
const organization = (row: Line) => row.orgName || '原单缺少组织资料'
const isReturn = (row: Line) => row.orderType === props.kind + '退货单'
const subtotals = computed(() => [false, true].map(refund => {
  const sum = props.rows.reduce((amount, row) =>
    isReturn(row) === refund ? amount + Math.round((Number(row.totalAmount) || 0) * 10000) : amount, 0)
  return currency((refund ? Math.abs(sum) : sum) / 10000)
}))
function view(row: Line) {
  selected.value = row
  open.value = true
}
watch(() => props.rows, () => { open.value = false })
onDeactivated(() => { open.value = false })
</script>

<template>
  <section class="posted-details" aria-label="已审核的商品明细">
    <el-table v-show="!open" class="grid-table" v-loading="loading" :data="rows" height="100%" @row-click="view"
      empty-text="没有符合条件的已审核明细，可重置筛选或检查原单审核状态">
      <el-table-column label="业务" width="108">
        <template #default="{ row }">
          <span :class="['kind', { refund: isReturn(row) }]">{{ row.orderType }}</span>
        </template>
      </el-table-column>
      <el-table-column label="商品" min-width="146">
        <template #default="{ row }">
          <strong>{{ row.productName || '原单缺少商品资料' }}</strong>
          <small v-if="row.auxiliaryAttr">{{ row.auxiliaryAttr }}</small>
        </template>
      </el-table-column>
      <el-table-column :label="partnerLabel" min-width="146">
        <template #default="{ row }">{{ partner(row) }}<small>{{ organization(row) }}</small></template>
      </el-table-column>
      <el-table-column prop="warehouse" label="仓库" min-width="90" />
      <el-table-column label="数量" align="right" min-width="90">
        <template #default="{ row }">{{ row.quantity }} {{ row.unit }}</template>
      </el-table-column>
      <el-table-column label="含税金额" min-width="120" align="right">
        <template #default="{ row }"><strong :class="{ refund: isReturn(row) }">{{ currency(row.totalAmount) }}</strong></template>
      </el-table-column>
      <el-table-column label="单号 / 时间" min-width="190">
        <template #default="{ row }">{{ row.orderNo }}<small>{{ row.orderDate }}</small></template>
      </el-table-column>
      <el-table-column label="操作" width="74" align="center" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click.stop="view(row)">详情</el-button>
        </template>
      </el-table-column>
    </el-table>
    <footer v-show="!open">
      <el-pagination :current-page="page" :page-size="size" :page-sizes="[10, 20, 30, 50]"
        :total="total" :pager-count="5" layout="total, sizes, prev, pager, next"
        @size-change="emit('size', $event)" @current-change="emit('page', $event)" />
      <div class="amount-summary">
        <span>本页{{ kind }}含税额 <strong class="amount-value">{{ subtotals[0] }}</strong></span>
        <span>本页退货含税额 <strong class="amount-value refund">{{ subtotals[1] }}</strong></span>
      </div>
    </footer>
    <DocumentPanel v-if="open" :title="selected?.orderType + ' · 商品明细'" back="返回明细列表"
      class="posted-line-panel" @close="open = false">
      <dl v-if="selected" class="line-detail">
        <dt>商品</dt><dd>{{ selected.productName || '原单缺少商品资料' }} {{ selected.auxiliaryAttr }}</dd>
        <dt>单号</dt><dd>{{ selected.orderNo }}</dd>
        <dt>单据时间</dt><dd>{{ selected.orderDate }}</dd>
        <dt>{{ partnerLabel }}</dt><dd>{{ partner(selected) }}</dd>
        <dt>所属组织</dt><dd>{{ organization(selected) }}</dd>
        <dt>仓库</dt><dd>{{ selected.warehouse || '未记录' }}</dd>
        <dt>数量 × 单价</dt><dd>{{ selected.quantity }} {{ selected.unit }} × {{ currency(selected.unitPrice) }}</dd>
        <dt>折扣额</dt><dd>{{ currency(selected.discountAmount) }}</dd>
        <dt>未税金额</dt><dd>{{ currency(selected.amount) }}</dd>
        <dt>税额</dt><dd>{{ currency(selected.taxAmount) }}</dd>
        <dt>含税金额</dt><dd><strong>{{ currency(selected.totalAmount) }}</strong></dd>
        <dt>备注</dt><dd>{{ selected.remark || '无' }}</dd>
      </dl>
    </DocumentPanel>
  </section>
</template>

<style scoped>
.posted-details {
  min-height: 260px; flex: 1; display: flex; flex-direction: column; background: white;
  border: 1px solid #e0e9eb; border-radius: 10px; overflow: hidden; font-variant-numeric: tabular-nums;
}
.posted-line-panel { overflow: auto; }
.grid-table { flex: 1; min-height: 0; }
.grid-table :deep(.el-table__row) { cursor: pointer; }
.grid-table :deep(.cell) { overflow-wrap: anywhere; word-break: normal; }
small { display: block; color: #60778a; font-size: 12px; line-height: 1.6; margin-top: 3px; }
.kind { white-space: nowrap; color: #086e61; background: #e7f6f3; padding: 4px 6px; border-radius: 5px; font-size: 12px; }
.kind.refund { background: #fff2e7; }
.refund { color: #9d4817; }
footer, .amount-summary { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 20px; }
footer { padding: 13px 16px; justify-content: space-between; }
.amount-summary { font-size: 13px; color: #465e71; }
.amount-value { font-size: 15px; margin-left: 4px; }
.line-detail { display: grid; grid-template-columns: auto 1fr; gap: 12px 22px; padding: 6px; margin: 0; }
.line-detail dt { color: #526979; }
.line-detail dd { overflow-wrap: anywhere; margin: 0; }
@media (max-width: 740px) {
  .posted-details { min-height: 450px; }
  footer :deep(.el-pagination) { flex-wrap: wrap; gap: 6px; }
  .amount-summary { gap: 6px 12px; }
}
</style>
