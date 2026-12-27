<template>
  <div v-show="!detailVisible" class="sales-book-form trade-register">
    <!-- 顶部操作栏 -->
    <div class="toolbar">
      <div class="toolbar-left">
        <!-- 左上角搜索组件 -->
        <GoodSearchForm
          :config="salesSearchConfig"
          :default-days="0"
          :model-value="searchModel"
          @update:model-value="(val) => Object.assign(searchModel, val)"
          class="mr-8"
          @search="onGoodSearch"
          ref="goodSearchRef"
        />
      </div>
      <div class="toolbar-right">
        <div class="btn-join">
          <template v-if="selected.length && !loading">
            <span>已选 {{ selected.length }} 张</span>
            <template v-if="allDraft">
              <el-button type="primary" plain @click="onBatchExamine(1)">审核订单</el-button>
              <el-button type="danger" plain @click="onBatchDelete">删除</el-button>
            </template>
            <el-button v-else-if="allApproved" @click="onBatchExamine(0)">反审核</el-button>
            <span v-else class="selection-hint">批量处理需选择审核状态相同、未出库的订单</span>
          </template>
          <OperationButtons
            :show-add="false"
            :show-batch="true"
            :show-refresh="false"
            :table-columns="columns"
            :import-template-api="importTemplate"
            :import-api="importOrders"
            template-file-name="销售订单导入模板"
            import-instructions="从第 3 行填写，带 * 的列必填。新订单填写来源订单号，同单续行从商品编号起填。仓库可留空。文件中所有订单一起校验并存为草稿。"
          />
          <el-button :loading="refreshing" plain @click="onRefresh">刷新</el-button>
        </div>
      </div>
    </div>

    <el-alert v-if="queryError" type="error" :title="queryError" :closable="false" show-icon>
      <el-button link @click="loadTableData">重新加载</el-button>
    </el-alert>
    <div class="table-section">
      <!-- 表格滚动容器 -->
      <div ref="registerGrid" class="table-wrapper">
        <el-table
          ref="tableRef"
          empty-text="没有符合条件的销售订单，可调整条件或点击重置"
          :data="pagedData" scrollbar-always-on max-height="clamp(300px, 100vh - 340px, 760px)"
          border
          style="width: 100%"
          :header-cell-style="{ background: '#fafafa' }"
          @selection-change="handleSelectionChange"
          v-loading="loading || batchBusy"
        >
          <el-table-column fixed="left" type="selection" width="42" align="center" />

          <!-- 动态列 -->
          <RegisterColumns :columns="columns" :summary-width="compact ? summaryWidth : 0" />
          <el-table-column fixed="right" label="下一步" :width="compact ? 108 : 160" align="center">
            <template #default="{ row }">
              <div class="op-row">
                <el-button type="primary" link @click="openDetail(row)">{{
                  row.examine === 1 ? (row.state >= 2 ? '查看详情' : '详情与出库') : '编辑 / 审核'
                }}</el-button>
                <el-button v-if="row.examine === 0 && row.state === 0" type="danger" link @click="onDelete(row)">删除</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 底部状态栏 -->
      <div class="status-bar">
        <div class="status-left">
          <el-pagination
            background
            :pager-count="5" :layout="compact ? 'prev, pager, next, total' : 'prev, pager, next, sizes, jumper, total'"
            :total="totalCount"
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
        <div class="status-right">
          <span>本页单据金额：{{ totalAmount.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
          <span class="ml-24">本页实际金额：{{ totalRealAmount.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
        </div>
      </div>
    </div>
  </div>
  <SalesBookDetailDialog
    v-if="detailVisible"
    v-model:visible="detailVisible"
    :record="currentRow"
    @changed="loadTableData"
    @resume="resumeOrder"
  />
</template>

<script setup lang="ts">
import {
  ref,
  reactive,
  computed,
  onMounted
} from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useHttp } from '@/plugins/http'
import { bookingColumns, useRegisterLayout } from '@/components/trade/registerColumns'
import RegisterColumns from '@/components/trade/RegisterColumns.vue'
import '@/components/trade/register.css'
import { inject } from 'vue'
import { routeLocationKey } from 'vue-router'
import { useDocumentList } from '@/composables/useDocumentList'
import SalesBookDetailDialog from './SalesBookDetailDialog.vue'

/** 外部组件 */
import type { GoodSearchConfig } from '@/components/goodSearchConpoent/type'
import GoodSearchForm from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import OperationButtons from '@/components/operationbuttons/OperationButtons.vue'

// 导入API
import salesBookApi, {
  type SaleOrderData,
  type SaleOrderQuery
} from '@/apis/sales/booking/salesBookApi'

const detailVisible = ref(false)
const currentRow = ref<SaleOrderData | null>(null)

// 加载状态
const loading = ref(false)
const refreshing = ref(false)

const openDetail = (row: SaleOrderData) => {
  currentRow.value = row
  detailVisible.value = true
}

// 表格数据
const tableData = ref<SaleOrderData[]>([])

// 分页数据
const totalCount = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)

const columns = bookingColumns(true)

// 审核状态映射
const examineMap: Record<number, string> = {
  0: '未审核',
  1: '已审核'
}

// 出库状态映射
const stateMap: Record<number, string> = {
  0: '未出库',
  1: '部分出库',
  2: '已出库',
  3: '关闭'
}

const salesSearchConfig: GoodSearchConfig = {
  showGoods: false, showSupplier: false, showCustomer: true, showPeople: false,
  showArrivalDate: false, showExamine: false, showState: false,
  customFields: [
    { key: 'examine', type: 'select', label: '请选择审核状态', options: statusOptions(examineMap) },
    { key: 'state', type: 'select', label: '请选择出库状态', options: statusOptions(stateMap) }
  ]
}
function statusOptions(labels: Record<number, string>) {
  return Object.entries(labels).map(([value, label]) => ({ label, value: Number(value) }))
}

/* 选择 / 排序 */
const selected = ref<SaleOrderData[]>([])
const allDraft = computed(() => selected.value.length > 0 && selected.value.every(row => row.state === 0 && row.examine === 0))
const allApproved = computed(() => selected.value.length > 0 && selected.value.every(row => row.state === 0 && row.examine === 1))
const handleSelectionChange = (rows: SaleOrderData[]) => {
  selected.value = rows
}

/* 合计 */
const totalAmount = computed(() => tableData.value.reduce((s, r) => s + Number(r.total || 0), 0))
const totalRealAmount = computed(() => tableData.value.reduce((s, r) => s + Number(r.actual || 0), 0))

// 分页数据
const pagedData = computed(() => tableData.value)

/** ---------------- 搜索组件对接（后端筛选） ---------------- */
type SearchFormData = {
  goods?: string
  number?: string
  supplier?: any
  people?: any
  user?: any
  startTime?: string
  endTime?: string
  startArrival?: string
  endArrival?: string
  examine?: number | string
  state?: number | string
  data?: string
  [k: string]: any
}

const route = inject(routeLocationKey, undefined)
const { registerGrid, compact, summaryWidth } = useRegisterLayout()
const routeNumber = typeof route?.query.number === 'string' ? route.query.number : ''
const searchModel = reactive<SearchFormData>({ number: routeNumber })
const goodSearchRef = ref<InstanceType<typeof GoodSearchForm> | null>(null)

// 加载表格数据
let activeFilters: Partial<SaleOrderQuery> = routeNumber ? { number: routeNumber } : {}
let requestVersion = 0
const queryError = ref('')
const batchBusy = ref(false)
useDocumentList(detailVisible, () => loadTableData(), () => {
  requestVersion++
  selected.value = []
  tableRef.value?.clearSelection?.()
  currentRow.value = null
})
const loadTableData = async (): Promise<boolean> => {
  const request = ++requestVersion
  queryError.value = ''
  try {
    loading.value = true
    const params: SaleOrderQuery = {
      pageIndex: currentPage.value,
      pageSize: pageSize.value,
      ...activeFilters
    }

    const response = await salesBookApi.getSaleOrdersList(params)
    if (request !== requestVersion) return false
    if (response.code === 10000 && response.data) {
      const last = Math.max(1, Math.ceil(Number(response.data.total || 0) / pageSize.value))
      if (currentPage.value > last) {
        currentPage.value = last
        return await loadTableData()
      }
      selected.value = []
      tableRef.value?.clearSelection?.()
      tableData.value = (response.data.rows || []).map(row=>({...row, customerName: row.customerName || row.customer}))
      totalCount.value = response.data.total || 0

      // 处理状态显示
      tableData.value.forEach((item) => {
        if (item.examine !== undefined) {
          ;(item as any).examineText = examineMap[item.examine] || '未知'
        }
        if (item.state !== undefined) {
          ;(item as any).stateText = stateMap[item.state] || '未知'
        }
      })
      return true
    }
    throw new Error(response.message || '获取数据失败')
  } catch (error) {
    if (request !== requestVersion) return false
    tableData.value = []
    totalCount.value = 0
    selected.value = []
    queryError.value = error instanceof Error ? error.message : '销售订单加载失败，请重新加载'
    return false
  } finally {
    if (request === requestVersion) loading.value = false
  }
}

async function resumeOrder() {
  const previous = currentRow.value
  if (!previous?.id || !detailVisible.value) return
  const loaded = await loadTableData()
  if (!detailVisible.value || previous !== currentRow.value) return
  const updated = loaded && tableData.value.find(row => row.id === previous.id)
  if (updated) currentRow.value = updated
  else {
    detailVisible.value = false
    ElMessage.warning(loaded ? '订单已不在当前筛选结果中，请重新查询。' : '无法更新订单状态，请刷新列表后重试。')
  }
}

const onGoodSearch = (payload: SearchFormData) => {
  // 构建查询参数
  const queryParams: Partial<SaleOrderQuery> = {}

  if (payload.number) queryParams.number = payload.number
  if (payload.customer) queryParams.customer = payload.customer
  if (payload.startTime) queryParams.startTime = payload.startTime
  if (payload.endTime) queryParams.endTime = payload.endTime
  if (payload.examine != null && payload.examine !== '') queryParams.examine = Number(payload.examine)
  if (payload.state != null && payload.state !== '') queryParams.state = Number(payload.state)
  if (payload.user) queryParams.user = payload.user
  if (payload.data) queryParams.data = payload.data // 修复：现在 SaleOrderQuery 有 data 属性了

  currentPage.value = 1
  activeFilters = queryParams
  loadTableData()
}

/** ---------------- 批量/导入/刷新 ---------------- */
const onRefresh = () => {
  if (refreshing.value) return
  refreshing.value = true
  loadTableData()
    .then((loaded) => {
      if (loaded) ElMessage.success('已刷新')
    })
    .catch(() => {
      // 错误处理
    })
    .finally(() => {
      refreshing.value = false
    })
}

async function importTemplate() {
  const { utils, write } = await import('xlsx')
  const book = utils.book_new()
  const headers = [
    '客户编号*', '单据日期*', '来源订单号*', '自动计算', '自动计算', '经办人编号',
    '预计交货日期', '物流信息', '订单备注', '商品编号*', '辅助属性', '单位*',
    '仓库编号', '单价*', '数量*', '折扣率%', '自动计算', '自动计算', '税率%',
    '自动计算', '自动计算', '商品备注'
  ]
  const sheet = utils.aoa_to_sheet([
    ['从第 3 行填数据。日期用文本 2026-12-01。同单下一行只填商品及后续列，不同订单分别填来源订单号。仓库可留空，发货时配货。'],
    headers
  ])
  sheet['!merges'] = [{ s: { r: 0, c: 0 }, e: { r: 0, c: headers.length - 1 } }]
  sheet['!cols'] = headers.map((_, i) => ({ wch: [0, 2, 9].includes(i) ? 26 : 18 }))
  utils.book_append_sheet(book, sheet, '销售订单')
  return new Blob([write(book, { bookType: 'xlsx', type: 'array' })], {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  })
}

async function importOrders(file: File) {
  if (!file.size || file.size > 5 * 1024 * 1024) throw new Error('请选择 5 MB 以内的模板')
  const frames = await useHttp().get<{ current: string; rows: { id: string; name: string }[] }>(
    '/j3-purchase/purchase-order/supply/frames'
  )
  if (frames.code !== 10000 || !frames.data) throw new Error('无法核对制单组织，请重试')
  const selected = sessionStorage.getItem('psi.tradeFrame') || frames.data.current
  const name = frames.data.rows.find((item) => item.id === selected)?.name
  if (frames.data.rows.length && !name) throw new Error('请回到销售订单重新选择制单组织')
  try {
    await ElMessageBox.confirm(
      '将“' + file.name + '”导入' + (name ? '“' + name + '”' : '账号所属组织') +
        '，生成未审核销售订单。发现重复编号或错误时整份文件不保存。',
      '确认导入销售订单',
      { confirmButtonText: '确认导入', cancelButtonText: '取消' }
    )
  } catch {
    throw new Error('已取消，未导入销售订单')
  }
  const response = await salesBookApi.importSaleOrders(file)
  if (response.code !== 10000 || response.data !== true)
    throw new Error(response.message || '导入失败，请核对模板')
  ElMessage.success('已导入未审核订单，请核对后审核')
  currentPage.value = 1
  await loadTableData()
  return true
}

const onDelete = (row: SaleOrderData) => processOrders('删除', row)
const onBatchDelete = () => processOrders('删除')
const onBatchExamine = (type: 1 | 0) => processOrders(type ? '审核' : '反审核')

async function processOrders(action: '审核' | '反审核' | '删除', single?: SaleOrderData) {
  if (loading.value || batchBusy.value) return
  const rows = single ? [single] : [...selected.value]
  const ids = rows.map(row => row.id?.trim() ?? '')
  const expected = action === '反审核' ? 1 : 0
  if (!rows.length || new Set(ids).size !== ids.length || rows.some((row, index) =>
    !ids[index] || ids[index] === '0' || row.state !== 0 || row.examine !== expected ||
    (action !== '删除' && !row.version?.trim())
  )) {
    ElMessage.warning('订单信息不完整或状态不一致，请刷新后重新选择')
    return
  }
  const version = requestVersion
  const summary = rows.slice(0, 3).map(row => row.number).join('、') + (rows.length > 3 ? ' 等' : '')
  const effect = action === '审核' ? '审核后可按订单发货，库存不变。'
    : action === '反审核' ? '已有出库记录的订单不能反审核。' : '删除后无法恢复。'
  batchBusy.value = true
  try {
    await ElMessageBox.confirm(
      `确认${action} ${rows.length} 张销售订单？${summary}。${effect}`,
      action + '销售订单', { type: 'warning', confirmButtonText: '确认' + action, cancelButtonText: '返回核对' }
    )
    if (version !== requestVersion || (!single && (rows.length !== selected.value.length ||
        rows.some((row, i) => row !== selected.value[i])))) {
      ElMessage.warning('列表或选中订单已变化，请重新核对')
      return
    }
    const response = action === '删除'
      ? await salesBookApi.deleteSaleOrders(ids)
      : await salesBookApi.verifySaleOrders({
          ids, versions: Object.fromEntries(rows.map((row, index) => [ids[index], row.version!])),
          num: action === '审核' ? 1 : 0
        })
    if (response.code !== 10000) throw new Error(response.message || action + '失败')
    selected.value = []
    tableRef.value?.clearSelection?.()
    ElMessage.success(`已${action} ${ids.length} 张销售订单`)
    await loadTableData()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error instanceof Error ? error.message : '未能确认结果，请刷新核对后再操作')
    }
  } finally {
    batchBusy.value = false
  }
}

// 分页处理
const handleSizeChange = (newSize: number) => {
  pageSize.value = newSize
  currentPage.value = 1
  loadTableData()
}

const handleCurrentChange = (newPage: number) => {
  currentPage.value = newPage
  loadTableData()
}

const tableRef = ref()
onMounted(() => { void loadTableData() })
</script>
