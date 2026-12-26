<template>
  <!-- 主弹窗 -->
  <el-dialog v-model="visible" :title="booking ? '选择订单商品' : sales ? '添加销售商品' : '选择商品'" :width="sales ? 'min(940px, 96vw)' : '92%'"
    :top="sales ? '5vh' : undefined" :class="['operation-pop-dialog', { 'sale-picker': sales }]"
    :close-on-click-modal="!sales" @closed="emit('close')" @opened="focusSearch">
    <div v-if="sales" class="sale-search">
      <el-input ref="searchInput" v-model="keyword" :prefix-icon="Search" placeholder="名称 / 编号 / 条码" clearable
        @clear="search" @keyup.enter="search" />
      <el-button type="primary" @click="search">查询商品</el-button>
      <el-button v-if="showSearchButton" @click="toggleSearchPopup">更多筛选</el-button>
      <el-button link type="primary" @click="addItem">去商品管理新增</el-button>
      <p v-if="booking">订购数量默认 1，修改即选中。可发库存已扣除占用，缺货也可接单。</p>
      <p v-else>点击商品行即可选中，可跨页多选。修改数量会自动选中该商品。</p>
      <div v-if="booking && stockError" class="stock-error" role="alert">{{ stockError }}
        <el-button link type="primary" @click="retryStock()">重新查库存</el-button>
      </div>
    </div>
    <div v-else class="product-search-row"><el-input v-model="keyword" placeholder="名称 / 编号 / 条码" clearable @keyup.enter="search" /><el-button type="primary" @click="search">查询商品</el-button><span>选择实际商品，数量可在开单前调整</span></div>
    <!-- 表格 -->
    <div class="table-container">
      <el-table
        ref="mainTable"
        v-loading="loading"
        :data="filteredData"
        row-key="id"
        :border="!sales"
        :max-height="sales ? '42vh' : undefined"
        :row-class-name="sales ? rowClass : undefined"
        @row-click="toggleSaleLine"
        style="width: 100%"
        @expand-change="handleExpandChange"
        empty-text="没有找到商品，请调整搜索条件，或前往商品管理新增"
      >
        <!-- 展开行的子表格 -->
        <template #default-expand-row="{ row }">
          <div v-if="row.children && row.children.length > 0" class="child-table-wrapper">
            <el-table
              :data="row.children"
              row-key="id"
              border
              style="width: 100%"
              @selection-change="(selection) => handleChildSelectChange(row, selection)"
            >
              <el-table-column type="selection" width="50" />
              <el-table-column prop="name" label="子商品名称" width="150" />
              <el-table-column prop="code" label="商品编号" />
              <el-table-column prop="model" label="规格型号" />
              <el-table-column prop="category" label="商品分类" />
              <el-table-column prop="unit" label="商品单位" />
              <el-table-column prop="purchasePrice" label="采购价格" />
              <el-table-column prop="salePrice" label="销售价格" />
              <el-table-column label="数量" width="100">
                <template #default="{ row: childRow }">
                  <el-input-number
                    v-model="childRow.quantity"
                    :min="1"
                    :controls="false"
                    size="small"
                    style="width: 80px"
                  />
                </template>
              </el-table-column>
            </el-table>
          </div>
        </template>
        <template v-if="sales">
          <el-table-column width="46" align="center">
            <template #default="{row}">
              <el-checkbox v-model="row._checked" :aria-label="'选择' + row.name" @change="handleSingleSelect(row)" />
            </template>
          </el-table-column>
          <el-table-column label="商品 / 编号" min-width="129">
            <template #default="{row, $index}">
              <strong class="sale-product">{{ row.name }}</strong>
              <small>{{ [row.code, row.model, row.unit].filter(Boolean).join(' · ') }}</small>
              <small class="mobile-price">单价 ¥{{ row.salePrice }}</small>
              <template v-if="booking && compact">
                <strong class="picker-stock" :class="{empty: !stock[$index]?.available}">{{ warehouse ? '指定仓可发' : '可发' }} {{ stockText($index, row.unit) }}</strong>
                <small v-if="stock[$index]">{{ stockReason(stock[$index]) }}</small>
              </template>
            </template>
          </el-table-column>
          <el-table-column v-if="!compact" label="销售单价（元）" align="right" width="134">
            <template #default="{row}">{{ booking ? Number(row.salePrice) : Number(row.salePrice).toFixed(4) }}</template>
          </el-table-column>
          <el-table-column v-if="booking && !compact" :label="warehouse ? '指定仓可发' : '可发库存'" width="192" align="center">
            <template #default="{row, $index}">
              <strong class="picker-stock" :class="{empty: !stock[$index]?.available}">{{ stockText($index, row.unit) }}</strong>
              <small v-if="stock[$index]">{{ stockReason(stock[$index]) }}</small>
            </template>
          </el-table-column>
          <el-table-column :label="booking ? '订购数量' : '销售数量'" :width="compact ? 106 : 146" align="center">
            <template #default="{row}">
              <el-input-number v-model="row.quantity" :min="0.0001" :max="99999999.9999" :precision="booking ? undefined : 4"
                :controls="false" :aria-label="row.name + (booking ? ' 的订购数量' : ' 的销售数量')" @change="changeQuantity(row)" />
            </template>
          </el-table-column>
          <el-table-column v-if="!compact && !booking" label="小计（元）" align="right" width="142">
            <template #default="{row}">{{ (row.salePrice * row.quantity).toFixed(4) }}</template>
          </el-table-column>
        </template>
        <template v-else>
        <!-- 合并了展开功能的选择列（放在最左侧并固定） -->
        <el-table-column width="50" align="center" fixed="left">
          <template #default="{ row }">
            <!-- 无子数据时显示勾选框 -->
            <template v-if="!row.children || row.children.length === 0">
              <el-checkbox
                v-model="row._checked"
                @change="handleSingleSelect(row)"
                size="small"
              />
            </template>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="商品名称" min-width="210" fixed="left" show-overflow-tooltip />
        <el-table-column prop="code" label="商品编号" min-width="170" show-overflow-tooltip />
        <el-table-column prop="model" label="规格型号" min-width="120" show-overflow-tooltip />
        <el-table-column prop="category" label="商品分类" min-width="110" show-overflow-tooltip />
        <el-table-column prop="brand" label="商品品牌" min-width="120" show-overflow-tooltip />
        <el-table-column prop="unit" label="商品单位" width="95" />
        <el-table-column prop="purchasePrice" label="采购价格" width="110" align="right" />
        <el-table-column prop="salePrice" label="销售价格" width="110" align="right" />
        <el-table-column prop="barcode" label="商品条码" min-width="185" show-overflow-tooltip />
        <el-table-column label="数量" width="100" fixed="right">
          <template #default="{ row }">
            <el-input-number
              v-model="row.quantity"
              :min="1"
              :controls="false"
              size="small"
              style="width: 80px"
            />
          </template>
        </el-table-column>
        </template>
      </el-table>
    </div>

    <!-- 分页 -->
    <div class="pagination-container">
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[30, 60, 90]"
        :layout="sales && compact ? 'total, prev, next' : 'total, sizes, prev, pager, next, jumper'"
        :total="total"
      />
    </div>

    <!-- 底部按钮 -->
    <template #footer>
      <div v-if="sales" class="sale-footer">
        <div v-if="mainSelectedItems.length" class="selection">
          <el-tag v-for="item in mainSelectedItems" :key="item.id" closable @close="unpick(item.id)">
            {{ item.name }} × {{ item.quantity }}
          </el-tag>
          <el-button link @click="clearSelection">清空已选</el-button>
        </div>
        <div class="confirm-sale">
          <strong>已选 {{ mainSelectedItems.length }} 种 · 未税 {{ booking ? Number(selectionTotal) : selectionTotal }} 元</strong>
          <el-button @click="cancel">取消</el-button>
          <el-button type="primary" :disabled="loading || !mainSelectedItems.length" @click="handleConfirm">
            {{ booking ? '加入订单' : '加入销售单' }}（{{ mainSelectedItems.length }}）
          </el-button>
        </div>
      </div>
      <div v-else class="dialog-footer">
        <el-button v-if="showSearchButton" @click="toggleSearchPopup">
          <el-icon><Filter /></el-icon><span>更多筛选</span>
        </el-button>

        <div class="right-buttons">
          <el-button v-if="mainSelectedItems.length || childSelectedItems.size" @click="clearSelection">清空已选</el-button>
          <el-button @click="cancel">取消</el-button>
          <el-button type="primary" :disabled="!mainSelectedItems.length && !childSelectedItems.size" @click="handleConfirm">确认选择（{{ mainSelectedItems.length + [...childSelectedItems.values()].reduce((count, rows) => count + rows.length, 0) }}）</el-button>
          <el-button type="success" @click="addItem">去商品管理新增</el-button>
        </div>
      </div>
    </template>

    <!-- 内嵌搜索小弹窗 -->
    <div class="search-popup-container" v-if="showSearchPopup">
      <SearchPopup
        :options="selectOptions"
        @close="showSearchPopup = false"
        @search="handleSearch"
      />
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Filter, Search } from '@element-plus/icons-vue'
import { useHttp } from '@/plugins/http'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
import SearchPopup from './SearchPopup.vue'
import { availability, stockReason, useStockPlan, type StockRow } from '@/views/sales/booking/stockPlan'
const props = withDefaults(defineProps<{
  sales?: boolean
  booking?: boolean
  warehouse?: string
  existing?: StockRow[]
  showSearchButton?: boolean
}>(), { existing: () => [], showSearchButton: true })
const emit = defineEmits(['confirm', 'close'])
const http = useHttp()
const visible = ref(true)
const loading = ref(false)
const keyword = ref('')
const filters = ref<Record<string, any>>({})
const filteredData = ref<any[]>([])
const candidates = computed(() => props.booking ? filteredData.value.map(row => ({
  goodsId: String(row.id), attr: row.selectedAttr || '', unit: row.unit,
  warehouse: props.warehouse || '', quantity: row.quantity || 1
})) : [])
const {plans: stock, error: stockError, refresh: retryStock, loading: checkingStock} =
  useStockPlan(candidates, computed(() => !props.booking), computed(() => props.existing))
function stockText(index: number, unit: string) {
  if (checkingStock.value) return '查询中…'
  return stockError.value ? '查询失败' : availability(stock.value[index], unit)
}
const total = ref(0)
const pagination = ref({ page: 1, pageSize: 30 })
const mainTable = ref()
const mainSelectedItems = ref<any[]>([])
const childSelectedItems = ref(new Map<string, any[]>())
const expandedRows = ref<string[]>([])
const showSearchPopup = ref(false)
const selectOptions = ref({ categories: [] as string[], brands: [] as string[], types: [] as string[] })
const compact = ref(window.innerWidth < 720)
const searchInput = ref<{focus: () => void}>()
const resize = () => { compact.value = window.innerWidth < 720 }
onMounted(() => { if (props.sales) window.addEventListener('resize', resize) })
onBeforeUnmount(() => {
  requestSequence++
  window.removeEventListener('resize', resize)
})
function focusSearch() {
  if (props.sales && !compact.value) searchInput.value?.focus()
}
function rowClass({row}: {row: any}) {
  return row._checked ? 'chosen-sale-item' : ''
}
function toggleSaleLine(row: any, _column: unknown, event: MouseEvent) {
  if (!props.sales || (event.target as Element)?.closest('.el-checkbox,.el-input-number,button,input')) return
  row._checked = !row._checked
  handleSingleSelect(row)
}
function changeQuantity(row: any) {
  if (!row.quantity) row.quantity = 1
  if (props.booking) row.quantity = Number(row.quantity.toFixed(4))
  row._checked = true
  handleSingleSelect(row)
  const index = mainSelectedItems.value.findIndex(item => item.id === row.id)
  mainSelectedItems.value[index] = row
}
function unpick(id: string) {
  const row = filteredData.value.find(item => item.id === id)
  if (row) row._checked = false
  mainSelectedItems.value = mainSelectedItems.value.filter(item => item.id !== id)
}
const selectionTotal = computed(() => (mainSelectedItems.value.reduce((sum, row) =>
  sum + Math.round(Number(row.salePrice) * Number(row.quantity) * 10000), 0) / 10000).toFixed(4))
let requestSequence = 0
async function loadProducts() {
  const sequence = ++requestSequence
  loading.value = true
  mainSelectedItems.value = mainSelectedItems.value.map(selected => filteredData.value.find(row => row.id === selected.id && row._checked) || selected)
  try {
    const response = await http.get<any>('/goods/query-list', {
      pageIndex: pagination.value.page, pageSize: pagination.value.pageSize,
      keyword: keyword.value.trim() || undefined, brand: filters.value.brand || undefined,
      category: filters.value.categoryId || undefined, spec: filters.value.type || undefined
    })
    if (sequence !== requestSequence) return
    if (response.code !== 10000) throw new Error(response.message || '商品加载失败')
    filteredData.value = (response.data?.rows || []).map((row: any) => ({
      ...row, id: String(row.id), code: row.number, model: row.spec || '',
      categoryId: row.category, category: row.categoryName || (row.category && row.category !== '0' ? row.category : '未分类'),
      barcode: row.code || '', purchasePrice: row.buy ?? 0, salePrice: row.sell ?? 0,
      quantity: mainSelectedItems.value.find(selected => selected.id === String(row.id))?.quantity || 1,
      _checked: mainSelectedItems.value.some(selected => selected.id === String(row.id))
    }))
    total.value = Number(response.data?.total || 0)
    selectOptions.value = {
      categories: [...new Set(filteredData.value.map(row => String(row.category || '')).filter(Boolean))],
      brands: [...new Set(filteredData.value.map(row => String(row.brand || '')).filter(Boolean))],
      types: [...new Set(filteredData.value.map(row => String(row.model || '')).filter(Boolean))]
    }
  } catch (error) {
    if (sequence !== requestSequence) return
    filteredData.value = []
    total.value = 0
    ElMessage.error(extractErrorMessage(error))
  } finally { if (sequence === requestSequence) loading.value = false }
}
function search() {
  if (pagination.value.page !== 1) pagination.value.page = 1
  else void loadProducts()
}
function handleSearch(value: Record<string, any>) {
  filters.value = { ...value, categoryId: filteredData.value.find(row => row.category === value.category)?.categoryId || (value.category === filters.value.category ? filters.value.categoryId : undefined) }
  keyword.value = value.keyword || ''
  showSearchPopup.value = false
  search()
}
function handleSingleSelect(row: any) {
  const index = mainSelectedItems.value.findIndex(selected => selected.id === row.id)
  if (row._checked && index < 0) mainSelectedItems.value.push(row)
  else if (!row._checked && index >= 0) mainSelectedItems.value.splice(index, 1)
}
function clearSelection() {
  mainSelectedItems.value = []
  childSelectedItems.value.clear()
  filteredData.value.forEach(row => { row._checked = false })
}
function handleChildSelectChange(parent: any, rows: any[]) {
  if (rows.length) childSelectedItems.value.set(String(parent.id), rows)
  else childSelectedItems.value.delete(String(parent.id))
}
function handleExpandChange(row: any, expanded: any) {
  const id = String(row.id)
  if (expanded && !expandedRows.value.includes(id)) expandedRows.value.push(id)
  else if (!expanded) expandedRows.value = expandedRows.value.filter(value => value !== id)
}
function handleConfirm() {
  if (props.sales && loading.value) return
  const selected = [...mainSelectedItems.value.map(row => {
    const current = filteredData.value.find(value => value.id === row.id)
    return { ...row, quantity: current?.quantity || row.quantity || 1 }
  }), ...[...childSelectedItems.value.entries()].flatMap(([parentId, rows]) => rows.map(row => ({ ...row, parentId })))]
  if (!selected.length) { ElMessage.warning('请先选择商品'); return }
  emit('confirm', selected)
  visible.value = false
}
function cancel() { visible.value = false }
function addItem() { window.open('/product-manage', '_blank', 'noopener') }
function toggleSearchPopup() { showSearchPopup.value = !showSearchPopup.value }
watch(() => [pagination.value.page, pagination.value.pageSize], loadProducts)
onMounted(loadProducts)
</script>

<style scoped>
.table-container {
  overflow-x: auto;
  max-height: 400px;
}
.pagination-container {
  text-align: center;
  margin-top: 10px;
}
.dialog-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.right-buttons {
  display: flex;
  gap: 10px;
}
.search-popup-container {
  position: absolute;
  bottom: 20px;
  left: 20px;
  z-index: 3001;
}
/* 移除不再使用的expand-button样式 */
/* 自定义展开行样式 */
:deep(.el-table__expanded-cell) {
  padding: 0 !important;
  background-color: #fafafa;
}
.child-table-wrapper {
  padding: 10px;
}
.child-table {
  width: 100%;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  overflow: hidden;
}
/* 固定列样式调整 */
:deep(.el-table__fixed-left) {
  box-shadow: 2px 0 6px rgba(0, 21, 41, 0.1);
  z-index: 4;
}
/* 确保两个固定列之间无缝连接 */
:deep(.el-table__fixed-left:last-child) {
  box-shadow: 2px 0 6px rgba(0, 21, 41, 0.1);
  z-index: 3;
}
</style>

<style scoped>.product-search-row{display:flex;gap:10px;align-items:center;margin-bottom:16px}.product-search-row .el-input{width:280px}.product-search-row>span{font-size:12px;color:#8490a3}@media(max-width:600px){.product-search-row{flex-wrap:wrap}.product-search-row .el-input{width:100%}.right-buttons{flex-wrap:wrap}}</style>
<style scoped>
:global(.el-dialog.sale-picker) { display:flex; flex-direction:column; max-height:90vh; }
:global(.el-dialog.sale-picker .el-dialog__body) { min-height:0; overflow:auto; }
.sale-search, .confirm-sale, .selection { display:flex; flex-wrap:wrap; align-items:center; gap:10px; }
.sale-search .el-input { flex:1 1 240px; max-width:430px; }
.sale-search .el-button, .confirm-sale .el-button { margin:0; }
.sale-search p { flex: 1 0 100%; margin:2px 0 14px; color:var(--el-text-color-regular); line-height:1.5; }
.sale-search + .table-container { max-height:none; }
.sale-search + .table-container :deep(.el-table__row) { cursor:pointer; }
.sale-search + .table-container :deep(.chosen-sale-item td) { background:var(--el-color-primary-light-9); }
.sale-search + .table-container :deep(.el-input-number) { width:100%; }
.sale-product, small { display:block; overflow-wrap:anywhere; }
small { color:var(--el-text-color-regular); font-size:12px; }
.mobile-price { display:none; }
.picker-stock { color:var(--el-color-success-dark-2); font-variant-numeric:tabular-nums; }
.picker-stock.empty { color:var(--el-text-color-regular); }
.stock-error { flex-basis:100%; color:var(--el-color-danger); margin-bottom:10px; }
.selection { max-height:74px; overflow:auto; margin-bottom:12px; }
.selection .el-tag { max-width:100%; }
.selection :deep(.el-tag__content) { overflow:hidden; text-overflow:ellipsis; }
.confirm-sale { border-top:1px solid var(--el-border-color); padding-top:16px; justify-content:flex-end; }
.confirm-sale strong { margin-right:auto; font-size:14px; }
.sale-search ~ .pagination-container { overflow-x:auto; }
@media(max-width:719px){
  .mobile-price { display:block; }
  .confirm-sale strong { width:100%; text-align:left; }
  .sale-search .el-input { flex-basis:100%; max-width:none; }
  .sale-search + .table-container :deep(.cell) { padding:0 4px; }
  .sale-search .el-button { padding-inline:8px; }
}
</style>
