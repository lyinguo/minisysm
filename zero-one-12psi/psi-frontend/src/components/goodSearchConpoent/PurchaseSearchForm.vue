<template>
  <GoodSearchForm
    :model-value="searchModel"
    :config="searchConfig"
    :default-days="defaultDays"
    @update:model-value="handleModelValueUpdate"
    @search="submitFilters"
    ref="goodSearchRef"
  />
</template>

<script setup lang="ts">
import { ref, reactive, watch, onDeactivated, onBeforeUnmount } from 'vue'
import GoodSearchForm from './GoodSearchForm.vue'
import type { SearchFormData, GoodSearchConfig } from './type'
import { PurchaseOrderAPI, type PurchaseOrderListQuery, type PurchaseOrderListItem } from '@/apis/purchase/PurchaseBooking/order'
import type { ApiResponse, PageDTO } from '@/apis/type'

/**
 * 组件属性
 */
interface Props {
  initialNumber?: string
  /** 分页页码 */
  pageIndex?: number
  /** 每页条数 */
  pageSize?: number
  /** 默认日期范围（天数） */
  defaultDays?: number
}

/**
 * 组件事件
 */
interface Emits {
  (e: 'update:pageIndex', page: number): void
  /** 搜索事件：返回查询参数和结果 */
  (e: 'search', query: PurchaseOrderListQuery, result: PageDTO<PurchaseOrderListItem>): void
  /** 查询参数变化事件 */
  (e: 'query-change', query: PurchaseOrderListQuery): void
  /** 加载状态变化事件 */
  (e: 'load-error', message: string): void
  (e: 'loading-change', loading: boolean): void
}

const props = withDefaults(defineProps<Props>(), {
  pageIndex: 1,
  pageSize: 10,
  defaultDays: 30
})

const emit = defineEmits<Emits>()

// 搜索表单引用
const goodSearchRef = ref<InstanceType<typeof GoodSearchForm> | null>(null)

// 搜索表单数据
const searchModel = reactive<SearchFormData>({ number: props.initialNumber || '' })

// 搜索配置：只显示采购订单需要的字段
const searchConfig: GoodSearchConfig = {
  inline: false, // 使用 Popover 模式
  showGoods: true, // 商品名称
  showNumber: true, // 单据编号
  showSupplier: true, // 供应商
  showCustomer: false, // 不显示客户
  showWarehouse: false, // 不显示仓库
  showAccount: false, // 不显示资金账户
  showPeople: true, // 关联人员
  showUser: true, // 制单人
  showBillDate: true, // 单据日期范围
  showArrivalDate: true,
  expectedArrival: true,
  showExamine: false,
  customFields: [{
    key: 'examine', type: 'select', label: '请选择审核状态', clearable: true,
    options: [{ label: '未审核', value: 1 }, { label: '待审核', value: '待审核' }, { label: '已审核', value: 2 }]
  }],
  showState: true, // 入库状态
  showRemark: true // 备注信息
}

// 加载状态
const loading = ref(false)
// 标记是否已经初始化过搜索
const hasInitialized = ref(false)

/**
 * 将对象值转换为文本
 */
const toText = (v: any): string => {
  if (v == null) return ''
  if (typeof v === 'object') {
    return String(v.id ?? v.value ?? v.label ?? v.name ?? v.text ?? '')
  }
  return String(v)
}

/**
 * 审核状态映射：数字 -> 文本
 */
const examineMap: Record<string | number, string> = {
  1: '0',
  2: '1'
}

/**
 * 入库状态映射：数字 -> 文本
 */
const stateMap: Record<string | number, string> = {
  1: '0',
  2: '1',
  3: '2',
  4: '3'
}

/**
 * 将 SearchFormData 转换为 PurchaseOrderListQuery
 */
const convertSearchToQuery = (cond: SearchFormData): PurchaseOrderListQuery => {
  const query: PurchaseOrderListQuery = {
    pageIndex: props.pageIndex,
    pageSize: props.pageSize
  }

  // 商品名称 -> name
  if (cond.goods) {
    query.name = cond.goods
  }

  // 单据编号 -> number
  if (cond.number) {
    query.number = cond.number
  }

  // 供应商（对象转文本）
  if (cond.supplier) {
    query.supplier = toText(cond.supplier)
  }

  // 关联人员（对象转文本）
  if (cond.people) {
    query.people = toText(cond.people)
  }

  // 制单人（对象转文本）
  if (cond.user) {
    query.user = toText(cond.user)
  }

  // 审核状态（数字转文本）
  if (cond.examine !== undefined && cond.examine !== null && cond.examine !== '') {
    query.examine = examineMap[cond.examine] || String(cond.examine)
  }

  // 入库状态（数字转文本）
  if (cond.state !== undefined && cond.state !== null && cond.state !== '') {
    query.state = stateMap[cond.state] || String(cond.state)
  }

  // 单据时间范围
  if (cond.startTime) {
    query.documentStartTime = cond.startTime
  }
  if (cond.endTime) {
    query.documentEndTime = cond.endTime
  }

  // 到货日期范围
  if (cond.startArrival) {
    query.arrivalStartTime = cond.startArrival
  }
  if (cond.endArrival) {
    query.arrivalEndTime = cond.endArrival
  }

  // 备注信息
  if (cond.data) {
    query.data = cond.data
  }

  return query
}

/**
 * 处理 model-value 更新
 */
const handleModelValueUpdate = (val: SearchFormData) => {
  Object.assign(searchModel, val)
}

/**
 * 处理搜索事件
 */
function submitFilters(formData: SearchFormData) {
  if (props.pageIndex !== 1) emit('update:pageIndex', 1)
  return handleSearch(formData, 1)
}

let requestVersion = 0
let pendingPage = ''
function cancelRead() {
  requestVersion++
  loading.value = false
  pendingPage = ''
}
onDeactivated(cancelRead)
onBeforeUnmount(cancelRead)
// Paging and refresh keep the last submitted filters, even while a new search is being typed.
let applied: SearchFormData = { number: props.initialNumber || '' }
const handleSearch = async (formData?: SearchFormData, pageIndex = props.pageIndex) => {
  const version = ++requestVersion
  if (formData) applied = { ...formData }
  const query = { ...convertSearchToQuery(applied), pageIndex }
  pendingPage = pageIndex + '/' + props.pageSize
  loading.value = true
  emit('loading-change', true)
  emit('load-error', '')
  try {
    const response = await PurchaseOrderAPI.getPurchaseOrderList(query)
    if (version !== requestVersion) return false
    if (response.code !== 10000 || !response.data) throw new Error(response.message || '获取采购订单列表失败')
    hasInitialized.value = true
    const last = Math.max(1, Math.ceil(Number(response.data.total || 0) / props.pageSize))
    if (pageIndex > last) {
      emit('update:pageIndex', last)
      return false
    }
    emit('search', query, response.data)
    emit('query-change', query)
    return true
  } catch (error: any) {
    if (version !== requestVersion) return false
    emit('load-error', error?.response?.data?.message || error?.message || '采购订单加载失败，请重新加载')
    emit('search', query, { pageIndex, pageSize: props.pageSize, rows: [], total: 0 })
    return false
  } finally {
    if (version === requestVersion) {
      loading.value = false
      emit('loading-change', false)
    }
  }
}

/**
 * 监听分页参数变化，自动触发搜索
 */
watch(
  () => [props.pageIndex, props.pageSize],
  () => {
    // 快速翻页时后发的请求优先。同一次筛选触发的页码归一不再重复查询。
    if (hasInitialized.value && (!loading.value || pendingPage !== props.pageIndex + '/' + props.pageSize)) {
      void handleSearch()
    }
  }
)

/**
 * 重置表单
 */
const resetForm = () => {
  if (goodSearchRef.value?.resetForm) {
    goodSearchRef.value.resetForm()
  }
}

/**
 * 暴露方法给父组件
 */
defineExpose({
  resetForm,
  search: handleSearch
})
</script>

