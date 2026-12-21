<template>
  <div class="inventory-search">
    <el-select
      v-model="warehouse" class="warehouse-filter" style="width: 244px" filterable clearable
      placeholder="全部仓库" aria-label="库存仓库" :loading="loading"
      @visible-change="loadWarehouses" @change="handleSearch(searchForm)"
    >
      <el-option v-for="item in warehouses" :key="item.id" :value="item.id" :label="item.label" />
    </el-select>
    <GoodSearchForm v-model="searchForm" :config="searchConfig" @reset="warehouse = ''" @search="handleSearch" />
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import GoodSearchForm from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import type { GoodSearchConfig, SearchFormData, TreeData } from '@/components/goodSearchConpoent/type'
import type { InventoryListRequest } from '@/apis/warehouse/inventory/type'
import { WarehouseAPI } from '@/apis/basicdata/warehouse'
import { getCategoryTree, type CategoryTreeNode } from '@/apis/assistantdata/productCategory'

const emit = defineEmits<{ search: [params: InventoryListRequest] }>()
const searchForm = ref<SearchFormData>({})
const warehouse = ref('')
const warehouses = ref<{ id: string; label: string }[]>([])
const loading = ref(false)

async function loadWarehouses(open: boolean) {
  if (!open || loading.value) return
  loading.value = true
  try {
    const choices = new Map<string, string>()
    let received = 0
    for (let pageIndex = 1; ; pageIndex++) {
      const { data } = await WarehouseAPI.getWarehouseList({ pageIndex, pageSize: 200 })
      if (!data?.rows) throw new Error('未返回仓库列表')
      received += data.rows.length
      const before = choices.size
      for (const row of data.rows) {
        if (!row.id || !row.name?.trim()) continue
        choices.set(String(row.id), row.name + ' · ' + (row.number || row.id))
      }
      if (choices.size === before || received >= data.total) break
    }
    warehouses.value = Array.from(choices, ([id, label]) => ({ id, label }))
  } catch {
    ElMessage.error('仓库列表加载失败，请重新展开选择框')
  } finally {
    loading.value = false
  }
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
      checkStrictly: true, renderAfterExpand: false, clearable: true, treeData: categories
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
    stockState: formData.stockState ? Number(formData.stockState) : undefined
  }
  for (const key of Object.keys(searchParams)) {
    if (searchParams[key] == null || searchParams[key] === '') delete searchParams[key]
  }
  emit('search', searchParams)
}
</script>

<style scoped>
.inventory-search { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; min-width: 0; }
</style>
