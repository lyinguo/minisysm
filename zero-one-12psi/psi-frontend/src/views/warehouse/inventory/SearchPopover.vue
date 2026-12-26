<template>
  <div class="inventory-search">
    <el-select-v2
      v-model="warehouse" class="warehouse-filter" filterable clearable remote
      placeholder="全部仓库 · 可搜名称或编号" aria-label="库存仓库"
      :options="warehouses" :loading="loading" :remote-method="searchWarehouses"
      :no-data-text="warehouseError || '未找到仓库'" @change="selectWarehouse"
    >
      <template #label>{{ selectedLabel }}</template>
      <template #footer v-if="warehouseError || more">
        <el-button link type="primary" :disabled="loading" @mousedown.prevent @click="loadPage">
          {{ warehouseError ? '重新加载仓库' : '加载更多仓库' }}
        </el-button>
      </template>
    </el-select-v2>
    <GoodSearchForm v-model="searchForm" :config="searchConfig" @reset="warehouse = ''" @search="handleSearch" />
  </div>
</template>

<script setup lang="ts">
import { onActivated, onBeforeUnmount, onDeactivated, onMounted, reactive, ref, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import GoodSearchForm from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import type { GoodSearchConfig, SearchFormData, TreeData } from '@/components/goodSearchConpoent/type'
import type { InventoryListRequest } from '@/apis/warehouse/inventory/type'
import { WarehouseAPI } from '@/apis/basicdata/warehouse'
import { getCategoryTree, type CategoryTreeNode } from '@/apis/assistantdata/productCategory'

const emit = defineEmits<{ search: [params: InventoryListRequest] }>()
const searchForm = ref<SearchFormData>({})
const warehouse = ref('')
const warehouses = shallowRef<{ value: string; label: string }[]>([])
const selectedLabel = ref('')
const loading = ref(false)
const more = ref(false)
const warehouseError = ref('')
const pageSize = 50
let keyword = ''
let pageIndex = 1
let requestId = 0
let active = true

function releaseOptions() {
  active = false
  requestId++
  loading.value = false
  more.value = false
  warehouses.value = []
  pageIndex = 1
}

onActivated(() => { active = true })
onDeactivated(releaseOptions)
onBeforeUnmount(releaseOptions)

function searchWarehouses(value: string) {
  if (!active) return
  const next = value.trim()
  // Opening a previously closed dropdown can repeat the very same remote query.
  if (next === keyword && !warehouseError.value && (loading.value || pageIndex > 1)) return
  keyword = next
  pageIndex = 1
  warehouses.value = []
  more.value = false
  return loadPage()
}

async function loadPage() {
  if (!active) return
  const id = ++requestId
  loading.value = true
  warehouseError.value = ''
  try {
    const params = { pageIndex, pageSize }
    // The API combines fields with AND. Search names and numbers independently.
    const results = await Promise.all((keyword ? [{name: keyword}, {number: keyword}] : [{}])
      .map(filters => WarehouseAPI.getWarehouseList({ ...params, ...filters })))
    if (id !== requestId) return
    const choices = new Map(warehouses.value.map(item => [item.value, item.label]))
    let hasMore = false
    for (const {data} of results) {
      if (!data?.rows) throw new Error('未返回仓库列表')
      if (data.rows.length && pageIndex * pageSize < data.total) hasMore = true
      for (const row of data.rows) {
        if (row.id && row.name?.trim()) choices.set(String(row.id), row.name + ' · ' + (row.number || row.id))
      }
    }
    warehouses.value = Array.from(choices, ([value, label]) => ({ value, label }))
    if (choices.has(warehouse.value)) selectedLabel.value = choices.get(warehouse.value)!
    more.value = hasMore
    pageIndex++
  } catch {
    if (id !== requestId) return
    warehouseError.value = '仓库列表加载失败'
    ElMessage.error(warehouseError.value + '，请重试')
  } finally {
    if (id === requestId) loading.value = false
  }
}

function selectWarehouse(value?: string) {
  warehouse.value = value || ''
  selectedLabel.value = warehouses.value.find(item => item.value === value)?.label || ''
  handleSearch(searchForm.value)
}

function treeOptions(nodes: CategoryTreeNode[]): TreeData[] {
  return nodes.map(node => ({ value: String(node.id), label: node.name, children: treeOptions(node.tnChildren || []) }))
}
const categories = reactive<TreeData[]>([])
onMounted(async () => {
  try {
    const { data } = await getCategoryTree()
    if (data) categories.push(...treeOptions(Array.isArray(data) ? data : data.tnChildren || []))
  } catch {
    ElMessage.warning('商品类别加载失败，可按商品名称或仓库查询')
  }
})

const searchConfig = reactive<GoodSearchConfig>({
  showWarehouse: false,
  showGoods: false,
  showNumber: false,
  showSupplier: false,
  showPeople: false,
  showBillDate: false,
  showArrivalDate: false,
  showUser: false,
  showExamine: false,
  showState: false,
  showRemark: false,
  customFields: [
    { key: 'goodsName', label: '请输入商品名称', type: 'input' },
    { key: 'goodsNumber', label: '请输入商品编号', type: 'input' },
    { key: 'goodsSpec', label: '请输入商品型号', type: 'input' },
    {
      key: 'goodsCategoryId', label: '请选择商品类别', type: 'treeSelect',
      checkStrictly: true, renderAfterExpand: true, clearable: true, treeData: categories
    },
    { key: 'goodsBrand', label: '请输入商品品牌', type: 'input' },
    { key: 'goodsCode', label: '请输入商品条码', type: 'input' },
    { key: 'goodsRemark', label: '请输入商品备注', type: 'input' },
    {
      key: 'stockState',
      label: '请选择库存类型',
      type: 'select',
      options: [
        { label: '常规库存', value: 0 },
        { label: '非零库存', value: 1 },
        { label: '预警库存', value: 2 }
      ]
    }
  ]
})

// 处理搜索事件
function handleSearch(formData: SearchFormData) {
  const searchParams: InventoryListRequest = {
    goodsName: formData.goodsName,
    goodsNumber: formData.goodsNumber,
    goodsSpec: formData.goodsSpec,
    goodsCategoryId: formData.goodsCategoryId,
    goodsBrand: formData.goodsBrand,
    goodsCode: formData.goodsCode,
    goodsRemark: formData.goodsRemark,
    warehouseId: warehouse.value ? [warehouse.value] : undefined,
    stockState: formData.stockState != null && formData.stockState !== '' ? Number(formData.stockState) : undefined
  }
  for (const key of Object.keys(searchParams)) {
    if (searchParams[key] == null || searchParams[key] === '') delete searchParams[key]
  }
  emit('search', searchParams)
}
</script>

<style scoped>
.warehouse-filter { width: min(264px, 100%); }
.inventory-search { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; min-width: 0; }
</style>
