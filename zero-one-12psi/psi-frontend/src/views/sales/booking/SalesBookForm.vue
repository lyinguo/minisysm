<template>
  <div class="sales-book-form">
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
          <!-- 批量操作按钮组：当有选中项时显示 -->
          <template v-if="selected.length > 0">
            <el-popover
              class="btnGroupPopover"
              placement="bottom"
              popper-class="blockPopover"
              trigger="click"
            >
              <template #reference>
                <el-button type="info">操作</el-button>
              </template>
              <ul>
                <li @click="onBatchExamine(1)">审核</li>
                <li @click="onBatchExamine(0)">反审核</li>
              </ul>
            </el-popover>
            <el-button @click="onBatchDelete" type="info">删除</el-button>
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
          <el-button :loading="refreshing" type="primary" @click="onRefresh">刷新</el-button>
        </div>
      </div>
    </div>

    <!-- 表格 + 固定横向滚动条 + 状态栏 -->
    <div class="table-section">
      <!-- 表格滚动容器 -->
      <div ref="tableWrapper" class="table-wrapper">
        <el-table
          ref="tableRef"
          :data="pagedData"
          border
          style="width: 100%"
          :header-cell-style="{ background: '#fafafa' }"
          @selection-change="handleSelectionChange"
          v-loading="loading"
        >
          <el-table-column fixed="left" type="selection" width="48" align="center" />

          <!-- 动态列 -->
          <el-table-column
            v-for="col in columns"
            :key="col.prop"
            :prop="col.prop"
            :label="col.label"
            :width="col.width"
            align="center"
            header-align="center"
            :show-overflow-tooltip="true"
          >
            <template #header="{ column }">
              <div class="header-sortable">
                <span class="col-title">{{ column.label }}</span>
                <div v-if="col.sortable" class="sort-vertical">
                  <el-icon
                    :class="{ active: sortKey === col.prop && sortOrder === 'asc' }"
                    title="升序"
                    @click.stop="sortTable(col.prop, 'asc')"
                    ><ArrowUp
                  /></el-icon>
                  <el-icon
                    :class="{ active: sortKey === col.prop && sortOrder === 'desc' }"
                    title="降序"
                    @click.stop="sortTable(col.prop, 'desc')"
                    ><ArrowDown
                  /></el-icon>
                </div>
              </div>
            </template>
          </el-table-column>

          <!-- 操作列：灰描边、黑白配、无缝拼接、更多仅图标 -->
          <el-table-column fixed="right" label="相关操作" width="216" align="center">
            <template #default="scope">
              <div class="op-row">
                <el-button size="small" class="op-btn op-gray" @click="openDetail(scope.row)"
                  >{{ scope.row.examine === 1 ? '详情与出库' : '编辑 / 审核' }}</el-button
                >
                <el-button v-if="scope.row.examine===0 && scope.row.state===0" size="small" class="op-btn op-gray" @click="onDelete(scope.row)"
                  >删除</el-button
                >
                <el-dropdown trigger="click">
                  <el-button size="small" class="op-btn op-gray op-more">
                    <el-icon><ArrowDown /></el-icon>
                  </el-button>
                  <template #dropdown>
                    <!-- 只展示信息，禁交互 -->
                    <el-dropdown-menu class="info-dropdown">
                      <el-dropdown-item>单据号：{{ scope.row.number }}</el-dropdown-item>
                      <el-dropdown-item>客户：{{ scope.row.customerName }}</el-dropdown-item>
                      <el-dropdown-item
                        >金额：{{ scope.row.total?.toLocaleString() }}</el-dropdown-item
                      >
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 固定横向拖动条（紧贴状态栏上方；与表格联动） -->
      <div ref="xScroll" class="x-scroll scrollbar">
        <div ref="xInner" class="x-scroll-inner"></div>
      </div>

      <!-- 底部状态栏 -->
      <div class="status-bar">
        <div class="status-left">
          <el-pagination
            background
            layout="prev, pager, next, sizes, jumper, total"
            :total="totalCount"
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 30, 50, 100]"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
        <div class="status-right">
          <span>总单据金额：{{ totalAmount.toLocaleString() }}</span>
          <span class="ml-24">总实际金额：{{ totalRealAmount.toLocaleString() }}</span>
        </div>
      </div>
    </div>
    <SalesBookDetailDialog
      v-model:visible="detailVisible"
      :record="currentRow"
      @changed="loadTableData"
    />
  </div>
</template>

<script setup lang="ts">
import {
  ref,
  reactive,
  computed,
  onMounted,
  onBeforeUnmount,
  nextTick,
  defineAsyncComponent
} from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useHttp } from '@/plugins/http'
import { ArrowUp, ArrowDown } from '@element-plus/icons-vue'
import { useDocumentList } from '@/composables/useDocumentList'
import SalesBookDetailDialog from './SalesBookDetailDialog.vue'

/** 外部组件 */
import type { GoodSearchConfig } from '@/components/goodSearchConpoent/type'
import GoodSearchForm from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import OperationButtons from '@/components/operationbuttons/OperationButtons.vue'

// 导入API
import salesBookApi, {
  type SaleOrderData,
  type SaleOrderQuery,
  type SaleOrderVerifyRequest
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

const columns = [
  { prop: 'frame', label: '所属组织', width: 120 },
  { prop: 'customerName', label: '客户', width: 170 },
  { prop: 'customerNumber', label: '客户编号', width: 155 },
  { prop: 'time', label: '单据时间', width: 130, sortable: true },
  { prop: 'number', label: '单据编号', width: 200, sortable: true },
  { prop: 'total', label: '单据金额', width: 130, sortable: true },
  { prop: 'actual', label: '实际金额', width: 130, sortable: true },
  { prop: 'arrival', label: '到货日期', width: 130 },
  { prop: 'people', label: '关联人员', width: 120 },
  { prop: 'examineText', label: '审核状态', width: 100 },
  { prop: 'stateText', label: '出库状态', width: 100 },
  { prop: 'user', label: '制单人', width: 100 },
  { prop: 'data', label: '备注信息', width: 180 }
]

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
const handleSelectionChange = (rows: SaleOrderData[]) => {
  selected.value = rows
}

const sortKey = ref<string>('')
const sortOrder = ref<'asc' | 'desc' | ''>('')
const sortTable = (key: string, order: 'asc' | 'desc') => {
  sortKey.value = key
  sortOrder.value = order
  tableData.value.sort((a, b) => {
    const va = a[key as keyof SaleOrderData] as any
    const vb = b[key as keyof SaleOrderData] as any
    if (order === 'asc') return va > vb ? 1 : va < vb ? -1 : 0
    return va < vb ? 1 : va > vb ? -1 : 0
  })
}

/* 合计 */
const totalAmount = computed(() => tableData.value.reduce((s, r) => s + (r.total || 0), 0))
const totalRealAmount = computed(() => tableData.value.reduce((s, r) => s + (r.actual || 0), 0))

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

const searchModel = reactive<SearchFormData>({})
const goodSearchRef = ref<InstanceType<typeof GoodSearchForm> | null>(null)

// 加载表格数据
let activeFilters: Partial<SaleOrderQuery> = {}
let requestVersion = 0
useDocumentList(detailVisible, () => loadTableData(), () => {
  requestVersion++
  selected.value = []
  tableRef.value?.clearSelection?.()
  currentRow.value = null
})
const loadTableData = async (): Promise<boolean> => {
  const request = ++requestVersion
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
    ElMessage.error(error instanceof Error ? error.message : '加载数据失败')
    return false
  } finally {
    if (request === requestVersion) loading.value = false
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

/* 删除 */
const onDelete = (row: SaleOrderData) => {
  ElMessageBox.confirm(`确定删除单据【${row.number}】吗？`, '提示', {
    type: 'warning',
    confirmButtonText: '删除',
    cancelButtonText: '取消'
  })
    .then(async () => {
      if (!row.id) {
        ElMessage.error('单据ID不存在')
        return
      }
      try {
        // 修复：直接传递数组，而不是对象包装
        const response = await salesBookApi.deleteSaleOrders([row.id])
        if (response.code === 10000) {
          ElMessage.success('删除成功')
          loadTableData()
        } else {
          ElMessage.error(response.message || '删除失败')
        }
      } catch (error) {
        console.error('删除失败:', error)
        ElMessage.error('删除失败')
      }
    })
    .catch(() => {})
}

/* 批量审核/反审核 */
const onBatchExamine = async (type: 1 | 0) => {
  if (selected.value.length === 0) {
    ElMessage.warning('请选择要操作的单据')
    return
  }

  const validRows = selected.value.filter((row) => row.id)
  if (validRows.length === 0) {
    ElMessage.warning('选中的单据没有有效的ID')
    return
  }

  const ids = validRows.map((row) => row.id!)

  try {
    const request: SaleOrderVerifyRequest = {
      ids,
      versions: Object.fromEntries(validRows.map(row => [row.id!, row.version || ''])),
      num: type
    }
    const response = await salesBookApi.verifySaleOrders(request)
    if (response.code === 10000) {
      ElMessage.success(`操作成功！共处理 ${validRows.length} 条单据`)
      selected.value = []
      if (tableRef.value) {
        tableRef.value.clearSelection()
      }
      loadTableData()
    } else {
      ElMessage.error(response.message || '操作失败')
    }
  } catch (error) {
    console.error('操作失败:', error)
    ElMessage.error('操作失败')
  }
}

/* 批量删除 */
const onBatchDelete = () => {
  if (selected.value.length === 0) {
    ElMessage.warning('未选择要删除的数据！')
    return
  }

  const validRows = selected.value.filter((row) => row.id)
  if (validRows.length === 0) {
    ElMessage.warning('选中的单据没有有效的ID')
    return
  }

  const ids = validRows.map((row) => row.id!)

  ElMessageBox.confirm(`确定删除选中的 ${validRows.length} 条单据吗？`, '提示', {
    type: 'warning',
    confirmButtonText: '删除',
    cancelButtonText: '取消'
  })
    .then(async () => {
      try {
        // 修复：直接传递数组，而不是对象包装
        const response = await salesBookApi.deleteSaleOrders(ids)
        if (response.code === 10000) {
          ElMessage.success(`删除成功！共删除 ${validRows.length} 条单据`)
          selected.value = []
          if (tableRef.value) {
            tableRef.value.clearSelection()
          }
          loadTableData()
        } else {
          ElMessage.error(response.message || '删除失败')
        }
      } catch (error) {
        console.error('删除失败:', error)
        ElMessage.error('删除失败')
      }
    })
    .catch(() => {})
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

/* —— 固定横向滚动条：仅显示这一个，隐藏表格内部横向条 —— */
const tableRef = ref()
const tableWrapper = ref<HTMLElement | null>(null)
const bodyWrapper = ref<HTMLElement | null>(null)
const headerWrapper = ref<HTMLElement | null>(null)

const xScroll = ref<HTMLElement | null>(null)
const xInner = ref<HTMLElement | null>(null)
let ro: ResizeObserver | null = null

const setWidths = () => {
  if (!bodyWrapper.value || !xInner.value) return
  xInner.value.style.width = bodyWrapper.value.scrollWidth + 'px'
}

const bodyScroll = () => {
  if (!xScroll.value || !bodyWrapper.value) return
  if (xScroll.value.scrollLeft !== bodyWrapper.value.scrollLeft) {
    xScroll.value.scrollLeft = bodyWrapper.value.scrollLeft
  }
  if (headerWrapper.value) headerWrapper.value.scrollLeft = bodyWrapper.value.scrollLeft
}

const xScrollScroll = () => {
  if (!xScroll.value || !bodyWrapper.value) return
  if (bodyWrapper.value.scrollLeft !== xScroll.value.scrollLeft) {
    bodyWrapper.value.scrollLeft = xScroll.value.scrollLeft
    if (headerWrapper.value) headerWrapper.value.scrollLeft = xScroll.value.scrollLeft
  }
}

onMounted(async () => {
  // 加载初始数据
  loadTableData()

  await nextTick()
  const tableEl = (tableRef.value?.$el ?? null) as HTMLElement | null
  bodyWrapper.value = tableEl?.querySelector('.el-table__body-wrapper') as HTMLElement | null
  headerWrapper.value = tableEl?.querySelector('.el-table__header-wrapper') as HTMLElement | null

  if (bodyWrapper.value) {
    bodyWrapper.value.addEventListener('scroll', bodyScroll, { passive: true })
  }
  if (xScroll.value) {
    xScroll.value.addEventListener('scroll', xScrollScroll, { passive: true })
  }
  setWidths()
  if (bodyWrapper.value) {
    ro = new ResizeObserver(() => setWidths())
    ro.observe(bodyWrapper.value)
  }
})

onBeforeUnmount(() => {
  if (bodyWrapper.value) bodyWrapper.value.removeEventListener('scroll', bodyScroll)
  if (xScroll.value) xScroll.value.removeEventListener('scroll', xScrollScroll)
  if (ro && bodyWrapper.value) ro.unobserve(bodyWrapper.value)
  ro = null
})
</script>

<style scoped>
/* 批量 + 刷新贴合为一组 */
.btn-join {
  display: inline-flex;
  align-items: center;
}

/* 相邻边界合并成 1px，无缝贴合 */
.btn-join > * + * {
  margin-left: -1px;
}

/* 统一圆角：中间不圆角，仅两端有圆角 */
.btn-join :deep(.el-button) {
  border-radius: 0;
}
.btn-join :deep(.el-button:first-child) {
  border-top-left-radius: 4px;
  border-bottom-left-radius: 4px;
}
.btn-join :deep(.el-button:last-child) {
  border-top-right-radius: 4px;
  border-bottom-right-radius: 4px;
}

:root {
  --status-h: 20px;
}

.sales-book-form {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: #fff;
}

/* 顶部工具栏 */
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px;
}

/* 主体布局 */
.table-section {
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  position: relative;
}
.table-wrapper {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding-bottom: 14px;
  border-bottom: 1px solid #ebeef5;
}

/* ——隐藏表格自带横向滚动条—— */
.table-wrapper :deep(.el-table__body-wrapper) {
  overflow-x: hidden !important;
}
.table-wrapper :deep(.el-table__header-wrapper) {
  overflow: hidden !important;
}

/* 固定横向拖动条（紧贴状态栏上方） */
.x-scroll {
  position: absolute;
  left: 0;
  right: 0;
  bottom: var(--status-h);
  z-index: 6;
  height: 12px;
  overflow-x: auto;
  overflow-y: hidden;
  background: #f0f2f5;
  border-top: 1px solid #ebeef5;
}
.x-scroll-inner {
  height: 1px;
}

/* 统一滚动条样式（横/纵一致） */
.scrollbar::-webkit-scrollbar,
.table-wrapper::-webkit-scrollbar {
  height: 12px;
  width: 12px;
}
.scrollbar::-webkit-scrollbar-track,
.table-wrapper::-webkit-scrollbar-track {
  background: #f0f2f5;
  border-radius: 6px;
}
.scrollbar::-webkit-scrollbar-thumb,
.table-wrapper::-webkit-scrollbar-thumb {
  background: #c0c4cc;
  border-radius: 6px;
  border: 2px solid #f0f2f5;
}
.scrollbar::-webkit-scrollbar-thumb:hover,
.table-wrapper::-webkit-scrollbar-thumb:hover {
  background: #a8abb2;
}

/* 表头：列名 + 垂直排序箭头（列名右侧上下排列） */
.header-sortable {
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.col-title {
  white-space: nowrap;
}
.sort-vertical {
  display: inline-flex;
  flex-direction: column;
  margin-left: 4px;
  line-height: 10px;
}
.sort-vertical .el-icon {
  font-size: 14px;
  color: #c0c4cc;
  cursor: pointer;
}
.sort-vertical .el-icon.active {
  color: #409eff;
}

/* 相关操作三按钮：灰描边、黑白配、无缝拼接、hover 蓝高亮 */
.op-row {
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

/* 通用按钮外观 */
.op-btn {
  height: 28px;
  line-height: 26px;
  background: #fff;
  color: #606266;
  border: 1px solid #dcdfe6;
  border-radius: 0;
  padding: 0 10px;
  transition: all 0.15s ease;
}
/* 消除相邻边框双线，确保删除与下拉"贴合"（el-dropdown 也参与） */
.op-row > * + * {
  margin-left: -1px;
}
.op-btn + .op-btn {
  margin-left: -1px;
}

/* 仅两端保留圆角：第一个按钮左圆角，最后一个按钮右圆角 */
.op-row > :first-child .op-btn,
.op-row > :first-child.op-btn {
  border-top-left-radius: 4px;
  border-bottom-left-radius: 4px;
}
/* 下拉按钮去左圆角 */
:deep(.op-row .el-dropdown .el-button) {
  border-radius: 0 !important;
}
/* 下拉按钮位于末端时给右圆角 */
:deep(.op-row .el-dropdown:last-child .el-button) {
  border-top-right-radius: 4px !important;
  border-bottom-right-radius: 4px !important;
}

/* hover / focus 高亮 */
.op-btn:hover,
.op-btn:focus {
  border-color: #409eff;
  color: #409eff;
}
:deep(.op-row .el-dropdown .el-button:hover),
:deep(.op-row .el-dropdown .el-button:focus) {
  border-color: #409eff;
  color: #409eff;
}

/* 下拉菜单仅展示：不可交互 */
.info-dropdown {
  pointer-events: none;
}

/* 底部状态栏（贴底） */
.status-bar {
  position: sticky;
  bottom: 0;
  z-index: 5;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #f7f8fa;
  border-top: 1px solid #ebeef5;
  height: var(--status-h);
  padding: 4px 10px;
}
.status-right {
  font-size: 13px;
  color: #606266;
}
.ml-24 {
  margin-left: 24px;
}

/* 小工具类 */
.mr-8 {
  margin-right: 8px;
}
</style>
