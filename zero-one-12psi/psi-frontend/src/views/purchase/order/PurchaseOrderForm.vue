<template>
    <div v-show="!detailVisible" class="purchase-order-form trade-register">
      <!-- 顶部操作栏 -->
      <div class="toolbar">
        <div class="toolbar-left">
          <!-- 左上角搜索组件 -->
          <DocumentListSearch :compact="compact" kind="purchase" :initial-number="routeNumber" @search="onGoodSearch" />
        </div>
        <div class="toolbar-right">
          <div class="btn-join">
            <template v-if="selected.length">
              <span>已选 {{ selected.length }} 张</span>
              <el-button v-if="canCheck" :disabled="checking" type="primary" plain @click="onBatchCheck(1)">核对</el-button>
              <el-button v-if="canAudit" :disabled="checking" type="primary" plain @click="onBatchExamine(1)">审核</el-button>
              <el-button v-if="canUncheck" :disabled="checking" @click="onBatchCheck(0)">反核对</el-button>
              <el-button v-if="canReverse" :disabled="checking" @click="onBatchExamine(0)">反审核</el-button>
              <el-button v-if="canCheck && !canUncheck" :disabled="checking || deleting" @click="onBatchDelete" type="danger" plain>删除</el-button>
              <span v-if="!canCheck && !canUncheck && !canReverse" class="selection-hint">请选择审核状态相同的采购单</span>
            </template>
            <OperationButtons
              :show-add="false"
              :show-batch="true"
              :show-refresh="false"
              :table-columns="columns"
              :export-simple-report-api="handleExportSimpleReport"
              :import-api="PurchaseNoteAPI.importFile.bind(PurchaseNoteAPI)"
              :import-template-api="PurchaseNoteAPI.importTemplate.bind(PurchaseNoteAPI)"
              template-file-name="采购草稿导入模板"
              import-instructions="先下载专用模板并阅读“填写说明”，第3行开始填。填写供应商、商品和仓库编号；自动计算的金额列留空。上传后整批保存为草稿，不自动入库或付款；任意一行失败则整批不保存。"
              :selected-order-ids="selectedOrderIds"
              export-file-name="简单报表导出"
              @import-data="onImportData"
            />
            <el-button :loading="refreshing" plain @click="onRefresh">刷新</el-button>
          </div>
        </div>
      </div>

      <el-alert v-if="queryError" type="error" :closable="false" show-icon><template #title>{{ queryError }}</template><el-button @click="loadPurchaseList">重新加载</el-button></el-alert>
      <el-alert v-if="actionError" type="error" :title="actionError" :closable="false" show-icon />

      <div class="table-section">
        <!-- 表格滚动容器 -->
        <div ref="registerGrid" class="table-wrapper">
          <el-table
            ref="tableRef"
            v-loading="refreshing"
            empty-text="没有符合条件的采购单，可调整条件或点击重置"
          :data="pagedData" scrollbar-always-on max-height="clamp(300px, 100vh - 340px, 760px)"
            border
            style="width: 100%"
            :header-cell-style="{ background: '#fafafa' }"
            @selection-change="handleSelectionChange"
          >
            <!-- 左侧固定选择列 -->
            <el-table-column fixed="left" type="selection" width="42" align="center" />

            <RegisterColumns :columns="columns" :summary-width="compact ? summaryWidth : 0" />
          <!-- 核销状态：已核销 / 部分核销 时带小表格弹出 -->
            <el-table-column label="核销状态" width="120" align="center" header-align="center">
              <template #default="{ row }">
                <div class="status-with-trigger" v-if="row.writeoffStatus">
                  <span>{{ row.writeoffStatus }}</span>
                  <el-popover
                    v-if="row.writeoffStatus === '已核销' || row.writeoffStatus === '部分核销'"
                    placement="bottom"
                    trigger="click"
                    width="520"
                   @show="loadAssociated(row)">
                    <div class="inner-pop-table" v-loading="row.associatedLoading"><el-alert v-if="row.associatedError" type="error" :title="row.associatedError" :closable="false" />
                      <table>
                        <thead>
                          <tr>
                            <th>单据类型</th>
                            <th>单据时间</th>
                            <th>单据编号</th>
                            <th>核销金额</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr v-for="(d, i) in row.writeoffDetails" :key="i">
                            <td>{{ d.billType }}</td>
                            <td>{{ d.billTime }}</td>
                            <td>{{ d.billNo }}</td>
                            <td class="num">{{ formatNumber(d.amount) }}</td>
                          </tr>
                          <tr v-if="!row.writeoffDetails || row.writeoffDetails.length === 0">
                            <td colspan="4" class="empty">暂无数据</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                    <template #reference>
                      <el-button link class="mini-trigger">
                        <el-icon><ArrowDown /></el-icon>
                      </el-button>
                    </template>
                  </el-popover>
                </div>
              </template>
            </el-table-column>

            <!-- 费用状态：未结算 时可展开 -->
            <el-table-column label="费用状态" width="120" align="center" header-align="center">
              <template #default="{ row }">
                <div class="status-with-trigger" v-if="row.feeStatus">
                  <span>{{ row.feeStatus }}</span>
                  <el-popover
                    v-if="row.feeStatus !== '无需结算'"
                    placement="bottom"
                    trigger="click"
                    width="520"
                   @show="loadAssociated(row)">
                    <div class="inner-pop-table" v-loading="row.associatedLoading"><el-alert v-if="row.associatedError" type="error" :title="row.associatedError" :closable="false" />
                      <table>
                        <thead>
                          <tr>
                            <th>支出类别</th>
                            <th>金额</th>
                            <th>结算金额</th>
                            <th>结算状态</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr v-for="(d, i) in row.feeDetails" :key="i">
                            <td>{{ d.expenseType }}</td>
                            <td class="num">{{ formatNumber(d.amount) }}</td>
                            <td class="num">{{ formatNumber(d.settleAmount) }}</td>
                            <td>{{ d.settleStatus }}</td>
                          </tr>
                          <tr v-if="!row.feeDetails || row.feeDetails.length === 0">
                            <td colspan="4" class="empty">暂无数据</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                    <template #reference>
                      <el-button link class="mini-trigger">
                        <el-icon><ArrowDown /></el-icon>
                      </el-button>
                    </template>
                  </el-popover>
                </div>
              </template>
            </el-table-column>

            <!-- 发票状态：已开具 时可展开 -->
            <el-table-column label="发票状态" width="120" align="center" header-align="center">
              <template #default="{ row }">
                <div class="status-with-trigger" v-if="row.invoiceStatus">
                  <span>{{ row.invoiceStatus }}</span>
                  <el-popover
                    v-if="['部分开票', '已开票'].includes(row.invoiceStatus)"
                    placement="bottom"
                    trigger="click"
                    width="520"
                   @show="loadAssociated(row)">
                    <div class="inner-pop-table" v-loading="row.associatedLoading"><el-alert v-if="row.associatedError" type="error" :title="row.associatedError" :closable="false" />
                      <table>
                        <thead>
                          <tr>
                            <th>开票日期</th>
                            <th>发票号码</th>
                            <th>发票抬头</th>
                            <th>发票金额</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr v-for="(d, i) in row.invoiceDetails" :key="i">
                            <td>{{ d.invoiceDate }}</td>
                            <td>{{ d.invoiceNo }}</td>
                            <td>{{ d.invoiceTitle }}</td>
                            <td class="num">{{ formatNumber(d.invoiceAmount) }}</td>
                          </tr>
                          <tr v-if="!row.invoiceDetails || row.invoiceDetails.length === 0">
                            <td colspan="4" class="empty">暂无数据</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                    <template #reference>
                      <el-button link class="mini-trigger">
                        <el-icon><ArrowDown /></el-icon>
                      </el-button>
                    </template>
                  </el-popover>
                </div>
              </template>
            </el-table-column>

            <!-- 制单人 -->
            <el-table-column
              prop="maker"
              label="制单人"
              width="100"
              align="center"
              header-align="center"
            />

            <!-- 备注信息 -->
            <el-table-column
              prop="remark"
              label="备注信息"
              width="160"
              align="center"
              header-align="center"
              :show-overflow-tooltip="true"
            />

            <!-- 操作列 -->
            <el-table-column fixed="right" label="下一步" :width="compact ? 108 : 160" align="center">
              <template #default="{ row }">
                <div class="op-row">
                  <el-button type="primary" link @click="openDetail(row)">
                    {{ row.auditStatus === '已审核'
                      ? (row.writeoffStatus === '已核销' ? '已结清 · 详情' : '查看入库与付款')
                      : (row.checkStatus === '已核对' ? '去审核入库' : '去核对') }}
                  </el-button>
                  <el-button v-if="row.auditStatus === '未审核' && row.checkStatus === '未核对'" type="danger" link @click="onDelete(row)">
                    删除
                  </el-button>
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
              :total="serverTotal"
              v-model:current-page="currentPage"
              v-model:page-size="pageSize"
              :page-sizes="[10, 20, 30, 50, 100]"
            />
          </div>
          <div class="status-right">
            <span>本页单据金额：{{ totalBillAmount.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
            <span class="ml-24">本页实际金额：{{ totalRealAmount.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
            <span class="ml-24">本页单据付款：{{ totalPayment.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
            <span class="ml-24">本页核销金额：{{ totalWriteoff.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
            <span class="ml-24">本页单据费用：{{ totalFee.toLocaleString(undefined, { maximumFractionDigits: 4 }) }}</span>
          </div>
        </div>
      </div>

    </div>
    <PurchaseOrderDetailDialog v-if="detailVisible"
      v-model:visible="detailVisible"
      :record="currentRow"
      @changed="loadPurchaseList"
    />
  </template>

  <script setup lang="ts">
  import { ref, computed, onMounted, watch, inject } from 'vue'
  import { useDocumentList } from '@/composables/useDocumentList'
  import { routeLocationKey } from 'vue-router'
  import { ElMessage, ElMessageBox } from 'element-plus'
  import { ArrowDown } from '@element-plus/icons-vue'
  import { billColumns, useRegisterLayout } from '@/components/trade/registerColumns'
  import RegisterColumns from '@/components/trade/RegisterColumns.vue'
import '@/components/trade/register.css'
  import PurchaseOrderDetailDialog from './PurchaseOrderDetailDialog.vue'

  import DocumentListSearch from '@/components/trade/DocumentListSearch.vue'
  import { extractErrorMessage } from '@/apis/utils/jsonResponse'
  import OperationButtons from '@/components/operationbuttons/OperationButtons.vue'
  import { PurchaseNoteAPI } from '@/apis/purchase/purchaseOrder'

  /** 表格行结构 */
  interface WriteoffDetail {
    billType: string
    billTime: string
    billNo: string
    amount: number
  }

  interface FeeDetail {
    expenseType: string
    amount: number
    settleAmount: number
    settleStatus: string
  }

  interface InvoiceDetail {
    invoiceDate: string
    invoiceNo: string
    invoiceTitle: string
    invoiceAmount: number
  }

  interface RowData {
    version?: string
    id?: number | string // 订单ID
    org: string
    supplier: string
    billTime: string
    billNo: string
    billAmount: number
    realAmount: number
    paymentAmount: number
    writeoffAmount: number
    feeAmount: number
    relatedPerson: string
    auditStatus: string
    stockStatus: string
    writeoffStatus: string
    feeStatus: string
    invoiceStatus: string
    checkStatus: string
    arrivalDate: string
    maker: string
    remark: string
    associatedLoading?: boolean
    associatedLoaded?: boolean
    associatedError?: string
    writeoffDetails?: WriteoffDetail[]
    feeDetails?: FeeDetail[]
    invoiceDetails?: InvoiceDetail[]
  }

  const tableData = ref<RowData[]>([])
  const serverTotal = ref(0)
  const queryError = ref('')
  const route = inject(routeLocationKey, undefined)
  const { registerGrid, compact, summaryWidth } = useRegisterLayout()
  const routeNumber = computed(() => route?.path === '/purchase-order-report' && typeof route.query.number === 'string' ? route.query.number : '')
  const appliedQuery = ref<Record<string, any>>(routeNumber.value ? { number: routeNumber.value } : {})
  let querySequence = 0
  async function loadPurchaseList() {
    const sequence = ++querySequence
    refreshing.value = true
    queryError.value = ''
    try {
      const response = await PurchaseNoteAPI.getList({ ...appliedQuery.value, pageIndex: currentPage.value, pageSize: pageSize.value })
      if (sequence !== querySequence) return
      if (response.code !== 10000 || !response.data) throw new Error(response.message || '采购单加载失败')
      serverTotal.value = Number(response.data.total || 0)
      const lastPage = Math.max(1, Math.ceil(serverTotal.value / pageSize.value))
      if (currentPage.value > lastPage) { currentPage.value = lastPage; return }
      selected.value = []
      tableRef.value?.clearSelection?.()
      tableData.value = (response.data.rows || []).map(item => ({
        id: item.id, version:item.version, org: item.frameName || item.frame, supplier: item.supplierName || item.supplier,
        billTime: String(item.time || '').replace('T', ' '), billNo: item.number,
        billAmount: Number(item.total || 0), realAmount: Number(item.actual || 0), paymentAmount: Number(item.buyMoney || 0),
        writeoffAmount: Number(item.billMoney || 0), feeAmount: Number(item.cost || 0), relatedPerson: item.peopleName || item.people || '',
        auditStatus: Number(item.examine) === 1 ? '已审核' : '未审核', stockStatus: `${Number(item.stockRecords || 0)} 条`,
        writeoffStatus: ['未核销', '部分核销', '已核销'][Number(item.nucleus)] || '未核销',
        feeStatus: ['未结算', '部分结算', '已结算', '无需结算'][Number(item.cse)] || '未结算',
        invoiceStatus: ['未开票', '部分开票', '已开票', '无需开具'][Number(item.invoice)] || '未开票',
        checkStatus: Number(item.checkStatus) === 1 ? '已核对' : '未核对', arrivalDate: '',
        maker: item.userName || item.noteUser || '', remark: item.data || '', writeoffDetails: [], feeDetails: [], invoiceDetails: []
      }))
    } catch (error) {
      if (sequence !== querySequence) return
      tableData.value = []; serverTotal.value = 0
      selected.value = []
      queryError.value = extractErrorMessage(error)
    } finally { if (sequence === querySequence) refreshing.value = false }
  }

  const columns = billColumns(false)

/* 选择 */
  const selected = ref<RowData[]>([])
  const unposted = computed(() => selected.value.every(row => row.auditStatus === '未审核'))
  const canCheck = computed(() => unposted.value && selected.value.some(row => row.checkStatus === '未核对'))
  const canUncheck = computed(() => unposted.value && selected.value.some(row => row.checkStatus === '已核对'))
  const canAudit = computed(() => canUncheck.value && !canCheck.value)
  const canReverse = computed(() => selected.value.every(row => row.auditStatus === '已审核'))
  const handleSelectionChange = (rows: RowData[]) => {
    actionError.value = ''
    selected.value = rows
  }

  const selectedOrderIds = computed(() => selected.value.map(row => String(row.id ?? '').trim()))

  const handleExportSimpleReport = (ids: string | number) => PurchaseNoteAPI.exportSimpleReport(ids)

  /* 合计 / 分页 */
  const totalBillAmount = computed(() => tableData.value.reduce((s, r) => s + Number(r.billAmount || 0), 0))
  const totalRealAmount = computed(() => tableData.value.reduce((s, r) => s + Number(r.realAmount || 0), 0))
  const totalPayment = computed(() => tableData.value.reduce((s, r) => s + Number(r.paymentAmount || 0), 0))
  const totalWriteoff = computed(() =>
    tableData.value.reduce((s, r) => s + Number(r.writeoffAmount || 0), 0)
  )
  const totalFee = computed(() => tableData.value.reduce((s, r) => s + Number(r.feeAmount || 0), 0))

  const currentPage = ref(1)
  const pageSize = ref(10)
  const pagedData = computed(() => tableData.value)
  const refreshing = ref(false)
  const onGoodSearch = (payload: Record<string, any>) => {
    appliedQuery.value = {
      number: payload.number?.trim() || undefined, supplier: payload.supplier?.trim() || undefined,
      name: payload.goods?.trim() || undefined, people: payload.people?.trim() || undefined,
      noteUser: payload.user?.trim() || undefined, data: payload.data?.trim() || undefined,
      examine: payload.examine, startTime: payload.startTime || undefined, endTime: payload.endTime || undefined
    }
    if (currentPage.value !== 1) currentPage.value = 1
    else void loadPurchaseList()
  }
  const onRefresh = () => { if (!refreshing.value) void loadPurchaseList() }
  watch(routeNumber, number => {
    if (route?.path === '/purchase-order-report') onGoodSearch({ number })
  })
  watch(currentPage, () => { void loadPurchaseList() })
  watch(pageSize, () => { if (currentPage.value !== 1) currentPage.value = 1; else void loadPurchaseList() })

  /* File imports are persisted atomically by the dedicated procurement endpoint. */
  const onImportData = (event: { success: boolean; result?: { data?: string }; error?: unknown }) => {
    if (!event.success) {
      return
    }
    ElMessage.success(event.result?.data || '采购草稿导入成功，请查询并核对后审核')
    void loadPurchaseList()
  }

  async function loadAssociated(row: RowData) {
    if (row.associatedLoading || row.associatedLoaded || !row.id) return
    row.associatedLoading = true; row.associatedError = ''
    try {
      const response = await PurchaseNoteAPI.getDocument(String(row.id))
      if (response.code !== 10000 || !response.data) throw new Error(response.message || '关联记录读取失败')
      row.writeoffDetails = (response.data.settlements || []).map(item => ({ billType: ({ buy: '本单付款', omy: '付款单', bre: '采购退货单', bill: '核销单' } as Record<string, string>)[item.type] || item.type, billTime: String(item.time || '').replace('T', ' '), billNo: item.sourceNumber || item.source, amount: Number(item.money || 0) }))
      row.feeDetails = (response.data.expenses || []).map(item => ({ expenseType: item.expenseName || item.iet, amount: Number(item.money || 0), settleAmount: Number(item.settle || 0), settleStatus: ['未结算', '部分结算', '已结算'][Number(item.state || 0)] || '未结算' }))
      row.invoiceDetails = (response.data.invoices || []).map(item => ({ invoiceDate: String(item.time || '').replace('T', ' '), invoiceNo: item.number, invoiceTitle: item.title, invoiceAmount: Number(item.money || 0) }))
      row.associatedLoaded = true
    } catch (error) { row.associatedError = extractErrorMessage(error) }
    finally { row.associatedLoading = false }
  }

  /* 详情 */
  const detailVisible = ref(false)
  const currentRow = ref<Partial<RowData> | null>(null)
  const openDetail = (row: RowData) => {
    currentRow.value = row
    detailVisible.value = true
  }
  watch(() => route?.path === '/purchase-order-report' ? route.query.receipt : undefined, (id) => {
    if (typeof id === 'string' && id) {
      currentRow.value = { id }
      detailVisible.value = true
    }
  }, { immediate: true })
  useDocumentList(detailVisible, loadPurchaseList, () => {
    querySequence++
    selected.value = []
    tableRef.value?.clearSelection?.()
    currentRow.value = null
  }, 'receipt')
  const deleting = ref(false)
  const deletePurchases = async (ids: string[]) => {
    if (deleting.value || refreshing.value) return
    if (!ids.length) { ElMessage.warning('请先选择采购草稿'); return }
    deleting.value = true
    try {
      await ElMessageBox.confirm(`将永久删除 ${ids.length} 张采购草稿，删除后无法恢复。已核对、已审核或存在关联记录的单据不能删除，任一不符合条件将整批取消。`, '删除采购草稿', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' })
      const response = await PurchaseNoteAPI.remove(ids)
      if (response.code !== 10000) throw new Error(response.message || '采购草稿删除失败')
      await loadPurchaseList()
      ElMessage.success('采购草稿已删除，操作历史已保留')
    } catch (error) {
      if (error !== 'cancel' && error !== 'close') ElMessage.error(extractErrorMessage(error))
    } finally { deleting.value = false }
  }
  const onDelete = (row: RowData) => deletePurchases(row.id ? [String(row.id)] : [])
  const onBatchDelete = () => {
    const ids = selectedOrderIds.value
    if (ids.some(id => !id || id === '0') || new Set(ids).size !== ids.length) {
      ElMessage.error('采购单编号缺失或重复，请刷新后重新选择')
      return
    }
    return deletePurchases(ids)
  }
  const checking = ref(false)
  const actionError = ref('')
  const reviewedBatch = async (type:0|1,audit:boolean) => {
    if(checking.value || refreshing.value || deleting.value)return
    actionError.value=''
    const ids=selected.value.map(row=>String(row.id || ''))
    const versions:Record<string,string>={}
    if(!ids.length || ids.length>200 || new Set(ids).size!==ids.length || selected.value.some(row=>!row.id || !/^[0-9a-f]{64}$/.test(row.version || ''))) {
      actionError.value='请刷新列表，重新选择并核对全部采购单；缺少ID或版本时整批不能提交';return
    }
    selected.value.forEach(row=>{versions[String(row.id)]=row.version!})
    const operation=audit?(type?'审核':'反审核'):(type?'核对':'反核对')
    checking.value=true
    let committed=false
    try {
      await ElMessageBox.confirm(`确认${operation}当前列表选中的 ${ids.length} 张采购单？${audit?'将联动真实库存、付款和应付。':''}任一单据已变化或不符合条件，整批取消。`, `批量${operation}`, {type:'warning'})
      const response=await (audit?PurchaseNoteAPI.audit(ids,type===1,versions):PurchaseNoteAPI.check(ids,type===1,versions))
      if(response.code!==10000)throw new Error(response.message || `批量${operation}失败`)
      committed=true
      await loadPurchaseList()
      if(queryError.value)throw new Error('请求已成功提交，但列表刷新失败，请重新查询核对结果')
      ElMessage.success(`所选采购单已${operation}`)
    } catch(error) {
      if(error!=='cancel' && error!=='close')actionError.value=(committed?'操作已提交；':'')+extractErrorMessage(error)
    } finally {checking.value=false}
  }
  const onBatchExamine=(type:0|1)=>reviewedBatch(type,true)
  const onBatchCheck=(type:0|1)=>reviewedBatch(type,false)

  const tableRef = ref()
  onMounted(() => { void loadPurchaseList() })

  /* 工具函数：数字加千分位 */
  const formatNumber = (n: number | undefined | null) => {
    const num = Number(n ?? 0)
    return Number.isFinite(num) ? num.toLocaleString(undefined, { maximumFractionDigits: 4 }) : '0'
  }
</script>

<style scoped>
.status-with-trigger {
  display: inline-flex;
  align-items: center;
  gap: 2px;
}
.mini-trigger {
  padding: 0;
  min-height: 20px;
}

/* 内部弹窗表格 */
.inner-pop-table {
  width: 100%;
}
.inner-pop-table table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.inner-pop-table th,
.inner-pop-table td {
  border: 1px solid #ebeef5;
  padding: 4px 6px;
  text-align: center;
  white-space: normal;
}
.inner-pop-table th {
  background: #f5f7fa;
  font-weight: 500;
}
.inner-pop-table td.num {
  text-align: right;
}
.inner-pop-table td.empty {
  text-align: center;
  color: #909399;
}

</style>
