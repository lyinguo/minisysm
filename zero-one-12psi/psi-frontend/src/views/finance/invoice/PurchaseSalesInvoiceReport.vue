<template>
  <div class="invoice-report-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="left-actions">
        <GoodSearch v-model="searchFormData" :config="searchConfig" @search="handleSearch" />
      </div>

      <div class="right-actions">
        <el-button type="primary" :disabled="loading || partial || !filteredTableData.length" @click="handleExport" class="action-btn">
          <el-icon><Download /></el-icon>
          导出查询结果
        </el-button>
        <el-button type="info" @click="handleRefresh" class="action-btn">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </div>

    <el-alert v-if="partial" title="当前只显示部分记录，请缩小日期或单号范围后再导出。合计仅含已加载的记录。"
      type="warning" :closable="false" show-icon />
    <!-- 表格主区域 -->
    <div class="table-main-container">
      <el-table
        :data="pagedTableData"
        style="width: 100%; height: 100%"
        v-loading="loading"
        border
      >
        <el-table-column prop="invoiceNumber" label="发票号码" min-width="165" />
        <el-table-column prop="invoiceTitle" label="发票抬头" min-width="166" />
        <el-table-column prop="orderType" label="单据类型" width="120" align="center" />
        <el-table-column prop="organization" label="所属组织" width="120" align="center" />
        <el-table-column prop="contactUnit" label="往来单位" width="120" align="center" />
        <el-table-column prop="billDate" label="单据时间" width="120" align="center" />
        <el-table-column prop="billNo" label="单据编号" width="150" align="center" />
        <el-table-column prop="billAmount" label="单据金额" width="100" align="right" />
        <el-table-column prop="invoiceDate" label="开票时间" width="120" align="center" />
        <el-table-column prop="invoiceAmount" label="发票金额" width="100" align="right" />
        <el-table-column prop="invoiceStatus" label="原单开票状态" width="126" align="center" />
        <el-table-column prop="invoiceAttachment" label="开票附件" width="100" align="center" />
        <el-table-column
          prop="remark"
          label="备注信息"
          width="150"
          align="left"
          show-overflow-tooltip
        />

        <!-- 操作列 -->
        <el-table-column label="操作" width="84" fixed="right" align="center">
          <template #default="scope">
            <el-button type="primary" link @click="handleView(scope.row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 分页和统计 -->
    <div class="footer-container">
      <div class="pagination-container">
        <div class="pagination-left">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 30, 50]"
            :total="filteredTableData.length"
            layout="total, sizes, prev, pager, next, jumper"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
        <div class="amount-summary">
          <div class="amount-item">
            <span class="amount-label">原单金额（去重）</span>
            <span class="amount-value">{{ formatCurrency(totalBillAmount) }}</span>
          </div>
          <div class="amount-item">
            <span class="amount-label">发票总金额：</span>
            <span class="amount-value">{{ formatCurrency(totalInvoiceAmount) }}</span>
          </div>
        </div>
      </div>
    </div>

    <el-dialog v-model="showInvoiceDialog" title="发票详情" width="660px" class="invoice-readonly"
      append-to-body destroy-on-close @closed="detail = undefined">
      <template v-if="detail">
        <h3>开票记录 <span>只读</span></h3>
        <dl>
          <div><dt>发票号码</dt><dd>{{ detail.invoiceNumber || '未登记' }}</dd></div>
          <div><dt>开票日期</dt><dd>{{ detail.invoiceDate || '未登记' }}</dd></div>
          <div><dt>发票抬头</dt><dd>{{ detail.invoiceTitle || '未登记' }}</dd></div>
          <div><dt>本次开票金额</dt><dd>{{ formatCurrency(detail.invoiceAmount) }}</dd></div>
          <div><dt>开票附件</dt><dd>{{ detail.invoiceAttachment }}</dd></div>
          <div><dt>备注</dt><dd>{{ detail.remark || '无' }}</dd></div>
        </dl>
        <h3>来源单据</h3>
        <dl>
          <div><dt>单据编号</dt><dd>{{ detail.billNo || '未登记' }}</dd></div>
          <div><dt>单据类型</dt><dd>{{ detail.orderType || '未知' }}</dd></div>
          <div><dt>往来单位</dt><dd>{{ detail.contactUnit || '未登记' }}</dd></div>
          <div><dt>所属组织</dt><dd>{{ detail.organization || '未登记' }}</dd></div>
          <div><dt>单据金额</dt><dd>{{ formatCurrency(detail.billAmount) }}</dd></div>
          <div><dt>原单开票状态</dt><dd>{{ detail.invoiceStatus || '未知' }}</dd></div>
        </dl>
      </template>
      <template #footer><el-button type="primary" @click="showInvoiceDialog = false">关闭详情</el-button></template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { ElMessage } from 'element-plus'
import { Download, Refresh } from '@element-plus/icons-vue'
import GoodSearch from '@/components/goodSearchConpoent/GoodSearchForm.vue'
import type { SearchFormData, GoodSearchConfig } from '@/components/goodSearchConpoent/type'
import { TradeInvoiceAPI } from '@/apis/finance/otherDocuments'

const typeNameMap: Record<string, string> = {
  buy: '采购单',
  bre: '采购退货单',
  sell: '销售单',
  sre: '销售退货单'
}

// 搜索配置
const searchConfig: GoodSearchConfig = {
  inline: false,
  showGoods: false,
  showNumber: true,
  showSupplier: true,
  showCustomer: true,
  showPeople: false,
  showBillDate: false,
  showArrivalDate: false,
  showUser: false,
  showExamine: false,
  showState: false,
  showRemark: false,
  showWarehouse: false,
  customFields: [
    {
      key: 'orderType',
      type: 'select',
      label: '单据类型',
      options: [
        { label: '采购单', value: '采购单' },
        { label: '采购退货单', value: '采购退货单' },
        { label: '销售单', value: '销售单' },
        { label: '销售退货单', value: '销售退货单' }
      ]
    },
    {
      key: 'invoiceStartDate',
      label: '开具开始日期',
      type: 'date',
      clearable: true
    },
    {
      key: 'invoiceEndDate',
      label: '开具结束日期',
      type: 'date',
      clearable: true
    },
    {
      key: 'invoiceNumber',
      label: '发票号码',
      type: 'input',
      clearable: true
    },
    {
      key: 'invoiceTitle',
      label: '发票抬头',
      type: 'input',
      clearable: true
    }
  ]
}

// 搜索表单数据
const searchFormData = ref<SearchFormData>({
  number: '',
  supplier: '',
  customer: '',
  orderType: '',
  invoiceStartDate: '',
  invoiceEndDate: '',
  invoiceNumber: '',
  invoiceTitle: ''
})

// 表格数据
type InvoiceRow = {
  orderType: string
  organization: string
  contactUnit: string
  billDate: string
  billNo: string
  billAmount: number
  invoiceDate: string
  invoiceNumber: string
  invoiceTitle: string
  invoiceAmount: number
  invoiceStatus: string
  invoiceAttachment: string
  remark: string
}
const originalTableData = ref<InvoiceRow[]>([])

// 响应式数据
const currentPage = ref(1)
const pageSize = ref(10)
const loading = ref(false)
const partial = ref(false)
let requestSequence = 0
const detail = ref<InvoiceRow>()
const showInvoiceDialog = ref(false)

// 计算属性
const filteredTableData = computed(() => {
  let result = [...originalTableData.value]

  if (searchFormData.value.supplier) {
    result = result.filter((item) => ['采购单', '采购退货单'].includes(item.orderType) && item.contactUnit.includes(searchFormData.value.supplier as string))
  }

  if (searchFormData.value.customer) {
    result = result.filter((item) => ['销售单', '销售退货单'].includes(item.orderType) && item.contactUnit.includes(searchFormData.value.customer as string))
  }

  if (searchFormData.value.number) {
    result = result.filter((item) => item.billNo.includes(searchFormData.value.number as string))
  }

  if (searchFormData.value.orderType) {
    result = result.filter((item) => item.orderType === searchFormData.value.orderType)
  }

  if (searchFormData.value.invoiceNumber) {
    result = result.filter((item) =>
      item.invoiceNumber.includes(searchFormData.value.invoiceNumber as string)
    )
  }

  if (searchFormData.value.invoiceTitle) {
    result = result.filter((item) =>
      item.invoiceTitle.includes(searchFormData.value.invoiceTitle as string)
    )
  }

  if (searchFormData.value.invoiceStartDate || searchFormData.value.invoiceEndDate) {
    result = result.filter((item) => {
      if (!item.invoiceDate) return false
      return (
        (!searchFormData.value.invoiceStartDate || item.invoiceDate >= searchFormData.value.invoiceStartDate) &&
        (!searchFormData.value.invoiceEndDate || item.invoiceDate <= searchFormData.value.invoiceEndDate)
      )
    })
  }

  return result
})

const pagedTableData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return filteredTableData.value.slice(start, end)
})

const totalBillAmount = computed(() => {
  // One bill can have several invoices. Never count its full amount for every instalment.
  const seen = new Set<string>()
  return filteredTableData.value.reduce((sum, item) => {
    const key = JSON.stringify([item.orderType, item.organization, item.billNo])
    if (item.billNo && seen.has(key)) return sum
    seen.add(key)
    return sum + item.billAmount
  }, 0)
})

const totalInvoiceAmount = computed(() => {
  return filteredTableData.value.reduce((sum, item) => sum + item.invoiceAmount, 0)
})

// 方法
async function loadInvoiceReportData() {
  const sequence = ++requestSequence
  loading.value = true
  partial.value = false
  try {
    const params: Record<string, unknown> = {
      pageIndex: 1,
      pageSize: 9999
    }
    const form = searchFormData.value
    if (form.number) params.number = form.number
    // The shared picker supplies names, not supplier/customer IDs. Match names in the table.
    if (form.orderType) params.mold = Object.keys(typeNameMap).find(key => typeNameMap[key] === form.orderType)
    if (form.invoiceStartDate) params.startDate = form.invoiceStartDate
    if (form.invoiceEndDate) params.endDate = form.invoiceEndDate
    if (form.invoiceNumber) params.inr = form.invoiceNumber
    if (form.invoiceTitle) params.title = form.invoiceTitle

    const res = await TradeInvoiceAPI.report(params)
    if (sequence !== requestSequence) return
    if (res?.code === 10000 && res.data) {
      const rows = Array.isArray(res.data.rows) ? res.data.rows : []
      partial.value = Number(res.data.total || 0) > rows.length
      originalTableData.value = rows.map((item: Record<string, unknown>) => ({
        orderType: typeNameMap[String(item.type || '')] || String(item.type || ''),
        organization: String(item.frame ?? ''),
        contactUnit: String(item.businessUnit ?? ''),
        billDate: item.time ? String(item.time).slice(0, 10) : '',
        billNo: String(item.number ?? ''),
        billAmount: Number(item.total) || 0,
        invoiceDate: item.invTime ? String(item.invTime).slice(0, 10) : '',
        invoiceNumber: String(item.invNumber ?? ''),
        invoiceTitle: String(item.title ?? ''),
        invoiceAmount: Number(item.invMoney) || 0,
        invoiceStatus: String(item.invoice ?? ''),
        invoiceAttachment: ['', '[]', 'null', '0'].includes(String(item.file ?? '').trim()) ? '无' : '有附件',
        remark: String(item.data ?? '')
      }))
    } else {
      originalTableData.value = []
      if (res?.message) ElMessage.warning(res.message)
    }
  } catch {
    if (sequence !== requestSequence) return
    originalTableData.value = []
    ElMessage.error('加载购销发票报表失败')
  } finally {
    if (sequence === requestSequence) loading.value = false
  }
}

const handleSearch = (formData: SearchFormData) => {
  Object.assign(searchFormData.value, formData)
  currentPage.value = 1
  loadInvoiceReportData()
}

const handleRefresh = () => {
  Object.keys(searchFormData.value).forEach((key) => {
    (searchFormData.value as any)[key] = ''
  })
  currentPage.value = 1
  loadInvoiceReportData()
}

const handleExport = () => {
  if (!filteredTableData.value.length || loading.value || partial.value) return
  downloadCSV(prepareExportData())
}

// 准备导出数据
const prepareExportData = () => {
  const flatData: any[] = []

  filteredTableData.value.forEach((item) => {
    flatData.push({
      单据类型: item.orderType,
      所属组织: item.organization,
      往来单位: item.contactUnit,
      单据时间: item.billDate,
      单据编号: item.billNo,
      单据金额: item.billAmount,
      开票时间: item.invoiceDate,
      发票号码: item.invoiceNumber,
      发票抬头: item.invoiceTitle,
      发票金额: item.invoiceAmount,
      原单开票状态: item.invoiceStatus,
      开票附件: item.invoiceAttachment,
      备注信息: item.remark
    })
  })

  return flatData
}

// 下载CSV文件
const downloadCSV = (data: any[]) => {
  const headers = Object.keys(data[0]).join(',')
  const rows = data.map((row) =>
    Object.values(row)
      .map(value => {
        const text = String(value ?? '')
        const safe = typeof value === 'string' && /^\s*[=+@-]/.test(text) ? "'" + text : text
        return '"' + safe.replace(/"/g, '""') + '"'
      })
      .join(',')
  )

  const csvContent = [headers, ...rows].join('\n')
  const blob = new Blob(['\uFEFF', csvContent], { type: 'text/csv;charset=utf-8;' })
  const link = document.createElement('a')
  const url = URL.createObjectURL(blob)

  link.setAttribute('href', url)
  link.setAttribute('download', `购销发票报表_${new Date().toISOString().split('T')[0]}.csv`)
  link.style.visibility = 'hidden'

  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const formatCurrency = (value: number) => {
  return (
    '¥' +
    value.toLocaleString('zh-CN', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    })
  )
}

const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
}

const handleCurrentChange = (page: number) => {
  currentPage.value = page
}

function handleView(row: InvoiceRow) {
  detail.value = row
  showInvoiceDialog.value = true
}

const route = useRoute()
function enterReport() {
  const number = route?.query?.invoiceNumber
  if (typeof number === 'string' && number) {
    for (const key of Object.keys(searchFormData.value)) searchFormData.value[key] = ''
    searchFormData.value.invoiceNumber = number
    currentPage.value = 1
  }
  void loadInvoiceReportData()
}
onMounted(enterReport)
usePageRevisit(enterReport)
</script>

<style scoped>
.invoice-readonly h3 { font-size: 16px; color: var(--psi-ink); margin: 0 0 10px; }
.invoice-readonly h3 span { color: var(--psi-accent); font-size: 13px; margin-left: 6px; }
.invoice-readonly dl { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 16px; margin: 0; }
.invoice-readonly dl + h3 { border-top: 1px solid var(--psi-border); padding-top: 18px; margin-top: 18px; }
.invoice-readonly dt { color: var(--psi-muted); font-size: 13px; }
.invoice-readonly dd { margin: 4px 0 0; overflow-wrap: anywhere; color: var(--psi-ink); font-weight: 550; }
:global(.el-dialog.invoice-readonly) { display: flex; flex-direction: column; }
:global(.el-dialog.invoice-readonly .el-dialog__body) { overflow: auto; min-height: 0; }
@media (max-width: 490px) {
  .invoice-readonly dl { grid-template-columns: minmax(0,1fr); gap: 10px; }
}
.invoice-report-container {
  position: relative;
  padding: 16px;
  height: calc(100vh - 32px);
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
  overflow: hidden;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  padding: 12px 16px;
  background: #fff;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  flex-shrink: 0;
}

.left-actions {
  display: flex;
  align-items: center;
}

.right-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.action-btn {
  display: flex;
  align-items: center;
  gap: 4px;
}

/* 表格主容器 - 占据剩余空间 */
.table-main-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: white;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  overflow: hidden;
  min-height: 0;
}

/* 表格样式调整 */
:deep(.el-table) {
  flex: 1;
  height: 100% !important;
}

:deep(.el-table__body-wrapper) {
  height: calc(100% - 40px) !important;
}

/* 底部容器 */
.footer-container {
  flex-shrink: 0;
  margin-top: 12px;
}

.pagination-container {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background: white;
  border-radius: 6px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
  flex-wrap: wrap;
  gap: 16px;
}

.amount-summary {
  display: flex;
  gap: 20px;
  align-items: center;
}

.amount-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.amount-label {
  font-size: 14px;
  color: #606266;
  font-weight: 500;
  white-space: nowrap;
}

.amount-value {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  padding: 5px 12px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  background-color: #ffffff;
  min-width: 120px;
  text-align: center;
  display: inline-block;
}

/* 响应式设计 */
@media (max-width: 1200px) {
  .pagination-container {
    flex-direction: column;
    align-items: stretch;
    gap: 12px;
  }

  .pagination-left {
    justify-content: center;
  }

  .amount-summary {
    justify-content: center;
    flex-wrap: wrap;
  }
}

@media (max-width: 768px) {
  .invoice-report-container {
    padding: 8px;
    height: calc(100vh - 16px);
  }

  .header-actions {
    flex-direction: column;
    gap: 12px;
    align-items: stretch;
    padding: 12px;
  }

  .left-actions,
  .right-actions {
    justify-content: center;
  }

  .left-actions {
    border-bottom: 1px solid #e4e7ed;
    padding-bottom: 12px;
  }

  .pagination-container {
    padding: 8px 12px;
  }

  .amount-summary {
    gap: 12px;
  }

  .amount-item {
    flex-direction: column;
    gap: 4px;
    text-align: center;
  }

  .amount-value {
    min-width: 100px;
    padding: 4px 8px;
  }

  :deep(.el-pagination) {
    justify-content: center;
  }

  :deep(.el-pagination__sizes),
  :deep(.el-pagination__jump) {
    margin-top: 8px;
  }
}

/* 美化滚动条 */
:deep(.el-table__body-wrapper)::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

:deep(.el-table__body-wrapper)::-webkit-scrollbar-track {
  background: #f1f1f1;
  border-radius: 4px;
}

:deep(.el-table__body-wrapper)::-webkit-scrollbar-thumb {
  background: #c1c1c1;
  border-radius: 4px;
}

:deep(.el-table__body-wrapper)::-webkit-scrollbar-thumb:hover {
  background: #a8a8a8;
}
</style>
