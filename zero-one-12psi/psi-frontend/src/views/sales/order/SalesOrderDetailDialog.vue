<template>
  <DocumentPanel
    v-if="innerVisible"
    v-show="!returnPreviewVisible"
    class="sb-detail-dialog sales-order-detail"
    title="销售单详情"
    :back="backLabel"
    :data-sale-id="record?.id"
    :busy="saving"
    :dirty="hasUnsavedChanges && !isApproved && !isChecked"
    @close="innerVisible = false"
  >
    <el-alert v-if="orgTreeError" :title="orgTreeError" type="error" :closable="false" show-icon><el-button link @click="loadOrgOptions">重新加载组织</el-button></el-alert>
    <el-alert v-if="loadError" :title="loadError" type="error" :closable="false" show-icon><el-button link @click="loadDocument">重新加载单据</el-button></el-alert>
    <el-alert v-if="notice && !hasUnsavedChanges" class="review-throttle" :title="notice" type="warning" :closable="false" show-icon />
    <DocumentReviewStep v-if="currentDocument && !loading && !loadError"
      :approved="isApproved" :settled="Number(currentDocument.header.nucleus) === 2" :checked="isChecked" :dirty="hasUnsavedChanges" :busy="saving || waiting"
      @save="save" @check="toggleCheck" @audit="toggleApprove">
      <template #posted>
        <strong>已出库 · {{ receiptStatus }}</strong>
        <template v-if="canReceive">
          <el-button v-if="receiptAccess" type="primary" :disabled="saving || returnPreviewLoading" @click="toReceipt">去收款</el-button>
          <span v-else>请联系财务核对本单应收。</span>
        </template>
      </template>
      <el-button v-if="returnOrigin" :disabled="saving" @click="backToReturn">返回退货单</el-button>
      <template v-if="linkedOrder">
        <span>来源订单 {{ currentDocument.header.sourceNumber }}</span>
        <el-button v-if="!fromOrder" :disabled="saving" link type="primary" @click="backToOrder">返回销售订单</el-button>
      </template>
    </DocumentReviewStep>
    <!-- 顶部工具栏 -->
    <div ref="headerFormSectionRef" class="toolbar">
      <div class="left">
        <el-form
          ref="headerFormRef"
          :disabled="loading || saving || isApproved || isChecked"
          :model="header"
          :rules="headerFormRules"
          class="header-form"
          label-position="top"
          inline
          @submit.prevent
        >
          <!-- 所属组织 -->
          <el-form-item label="所属组织" prop="frame">
            <el-tree-select
              v-model="header.frame" :disabled="linkedOrder || !userStore.getUser?.roles?.includes('ROLE_ADMIN')"
              :data="orgTreeOptions"
              :props="orgTreeProps"
              placeholder="请选择所属组织"
              check-strictly
              clearable
              class="org-select"
            />
          </el-form-item>

          <!-- 客户选择 -->
          <el-form-item label="客户" prop="customerName">
            <el-input
              v-model="customerModel.name" :disabled="linkedOrder"
              placeholder="请选择客户"
              readonly
              clearable
              class="customer-input"
              style="cursor: pointer"
              @focus="!linkedOrder && (showCustomerDialog = true)"
              @clear="handleClearCustomer"
            >
              <template #suffix>
                <el-icon @click.stop="!linkedOrder && (showCustomerDialog = true)" style="cursor: pointer">
                  <ArrowDown />
                </el-icon>
              </template>
            </el-input>
          </el-form-item>

          <!-- 单据日期 -->
          <el-form-item label="单据日期" prop="documentDate">
            <el-date-picker
              v-model="header.documentDate"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="选择日期"
              class="date-input"
            />
          </el-form-item>

          <!-- 单据编号 -->
          <el-form-item label="单据编号" prop="documentNumber">
            <el-input
              readonly :title="header.documentNumber" :model-value="header.documentNumber"
              placeholder="自动生成"
              class="number-input"
            />
          </el-form-item>
        </el-form>

        <!-- 客户搜索对话框 -->
        <el-dialog
          v-model="showCustomerDialog"
          title="客户搜索"
          width="720px"
          append-to-body
          :close-on-click-modal="false"
          :modal="true"
          destroy-on-close
        >
          <div @click.stop @mousedown.stop @mouseup.stop>
            <Customer @search="handleCustomerSearch" />
          </div>
          <template #footer>
            <div @click.stop @mousedown.stop @mouseup.stop>
              <el-button @click="showCustomerDialog = false">关闭</el-button>
            </div>
          </template>
        </el-dialog>
      </div>

      <div v-if="currentDocument && !loading && !loadError && isApproved" class="right">
        <el-button :loading="returnPreviewLoading" :disabled="saving" @click="generateSalesReturn">查看可退明细</el-button>
        <el-button :loading="saving" :disabled="saving || waiting || returnPreviewLoading" @click="toggleApprove">反审核</el-button>
      </div>
    </div>

    <!-- 分割线 -->
    <div class="divider"></div>

    <!-- 主体内容 -->
    <div class="main">
      <!-- 表格部分 -->
      <div class="table-wrap">
        <el-table v-loading="loading" :data="tableData" border highlight-current-row style="width: 100%">
          <!-- 第一列：设置按钮 + 序号 -->
          <el-table-column label="设置" width="70" align="center">
            <template #header>
              <el-button type="text" size="small" @click="showColumnSetting = true">
                <el-icon><Setting /></el-icon>
              </el-button>
            </template>
            <template #default="scope">
              {{ scope.$index + 1 }}
            </template>
          </el-table-column>

          <!-- 第二列：操作 -->
          <el-table-column v-if="!isChecked && !isApproved" label="操作" width="100" align="center">
            <template #default="scope">
              <el-button
                v-if="!scope.row.productName"
                type="primary" link
                @click="openProductPopup(scope.$index)"
              >
                添加商品
              </el-button>
              <el-button v-else type="text" size="small" :disabled="linkedOrder && tableData.length===1" @click="deleteRow(scope.$index)">
                移除
              </el-button>
            </template>
          </el-table-column>

          <el-table-column v-if="visibleColumns.productName" prop="productName" label="商品名称" align="center" min-width="180" />
          <el-table-column
            v-if="visibleColumns.productCode"
            prop="productCode"
            label="商品编号"
            align="center"
          />
          <el-table-column v-if="visibleColumns.spec" prop="spec" label="规格型号" align="center" />
          <el-table-column v-if="visibleColumns.attr" prop="attr" label="辅助属性" align="center" />
          <el-table-column v-if="visibleColumns.unit" prop="unit" label="单位" align="center" />

          <!-- 仓库（表头带🔁批量按钮） -->
          <el-table-column v-if="visibleColumns.warehouse" label="仓库" align="center">
            <template #header>
              <div class="flex-center">
                <span>仓库</span>
                <!-- 批量选择按钮：打开批量仓库选择弹层 -->
                <el-popover v-if="!linkedOrder && !isApproved && !isChecked"
                  placement="bottom"
                  trigger="click"
                  :show-arrow="false"
                  :offset="6"
                  width="400"
                  v-model:visible="batchWarehouseVisible"
                >
                  <Warehouse @confirm="handleBatchWarehouseSelect" />
                  <template #reference>
                    <el-button type="primary" link>统一设置</el-button>
                  </template>
                </el-popover>
              </div>
            </template>

            <template #default="scope">
              <!-- 每行单独选择仓库 -->
              <span v-if="linkedOrder || isApproved || isChecked">{{ scope.row.warehouseName || scope.row.warehouse }}</span>
              <el-popover v-else
                placement="bottom"
                trigger="click"
                width="400"
                v-model:visible="rowPopoverVisible[scope.$index]"
                @show="currentWarehouseIndex = scope.$index"
              >
                <Warehouse @confirm="handleWarehouseConfirm" />
                <template #reference>
                  <el-button type="text" size="small">
                    {{ scope.row.warehouseName || scope.row.warehouse || '选择仓库' }}
                  </el-button>
                </template>
              </el-popover>
            </template>
          </el-table-column>

          <!-- 单价 -->
          <el-table-column label="单价" align="center">
            <template #default="{ row }">
              <div
                :contenteditable="!linkedOrder && !loading && !saving && !isApproved && !isChecked"
                class="editable-cell"
                @input="onEditableInput(row, 'price', $event)"
                @blur="onEditableBlur(row, 'price', $event)"
              >
                {{ row.price || '' }}
              </div>
            </template>
          </el-table-column>

          <!-- 数量 -->
          <el-table-column label="数量" align="center">
            <template #default="{ row }">
              <div
                :contenteditable="!loading && !saving && !isApproved && !isChecked"
                class="editable-cell"
                @input="onEditableInput(row, 'quantity', $event)"
                @blur="onEditableBlur(row, 'quantity', $event)"
              >
                {{ row.quantity || '' }}
              </div>
            </template>
          </el-table-column>

          <el-table-column
            v-if="visibleColumns.amount"
            prop="amount"
            label="金额"
            align="center"
            width="100"
          />

          <!-- 税率(%) -->
          <el-table-column label="税率(%)" align="center">
            <!-- 表头：标题 + 批量按钮 -->
            <template #header>
              <div class="flex-center">
                <span>税率(%)</span>
                <el-button v-if="!linkedOrder && !isApproved && !isChecked" type="primary" link @click="showTaxBatch = true">
                  统一设置
                </el-button>
              </div>
            </template>

            <!-- 单行编辑 -->
            <template #default="{ row }">
              <div
                :contenteditable="!linkedOrder && !loading && !saving && !isApproved && !isChecked"
                class="editable-cell"
                @input="onEditableInput(row, 'taxRate', $event)"
                @blur="onEditableBlur(row, 'taxRate', $event)"
              >
                {{ row.taxRate || '' }}
              </div>
            </template>
          </el-table-column>

          <el-table-column
            v-if="visibleColumns.taxAmount"
            prop="taxAmount"
            label="税额"
            align="center"
            width="100"
          />
          <el-table-column
            v-if="visibleColumns.total"
            prop="total"
            label="价税合计"
            align="center"
            width="110"
          />
          <!-- 备注信息 -->
          <el-table-column label="备注信息" align="center">
            <template #default="{ row }">
              <div
                :contenteditable="!loading && !saving && !isApproved && !isChecked"
                class="editable-cell"
                @input="onEditableInput(row, 'remark', $event)"
                @blur="onEditableBlur(row, 'remark', $event)"
              >
                {{ row.remark || '' }}
              </div>
            </template>
          </el-table-column>
        </el-table>

        <!-- 列显隐弹窗（⚙按钮触发） -->
        <el-dialog v-model="showColumnSetting" title="列显示设置" width="360px">
          <el-checkbox-group v-model="checkedColumns">
            <el-checkbox v-for="(label, key) in columnLabels" :key="key" :label="key">
              {{ label }}
            </el-checkbox>
          </el-checkbox-group>
          <template #footer>
            <el-button @click="showColumnSetting = false">关闭</el-button>
          </template>
        </el-dialog>

        <!-- 税率批量设置 -->
        <el-dialog v-model="showTaxBatch" title="批量设置税率" width="320px">
          <el-input v-model.number="batchTax" type="number" placeholder="请输入税率" />
          <template #footer>
            <el-button @click="showTaxBatch = false">取消</el-button>
            <el-button type="primary" @click="applyTaxBatch">保存</el-button>
          </template>
        </el-dialog>

        <!-- 你的商品选择弹窗（文件名：operationpoptable.vue） -->
        <OperationPopTable
          v-if="showProductPopup"
          @confirm="handleTableProductConfirm"
          @close="showProductPopup = false"
        />

        <!-- 状态栏 -->
        <div class="grid-status">
          <span class="status-item">总条数: {{ totalCount }}</span>
          <span class="status-item">总合计: {{ totalSum }}</span>
        </div>
      </div>

      <div class="divider"></div>

      <!-- 底部表单 -->
      <div ref="documentFormSectionRef" class="document-form-section">
        <DocumentForm ref="documentFormRef" :fields="purchaseBookFields" :optional-fields="['relatedPerson', 'logistics', ...((Number(documentFormRef?.formdata.receivedAmount) || 0) > 0 ? [] : ['settlementAccount'])]" :amount="documentNetAmount" :amount-precision="4" :computed-amounts="true" :disabled="loading || saving || isApproved || isChecked" />
      </div>
    </div>

  </DocumentPanel>
  <DocumentPanel
    v-if="innerVisible && returnPreviewVisible && returnPreview"
    class="sale-return-preview"
    title="销售退货来源预览"
    back="关闭预览"
    hide-close
    @close="returnPreviewVisible = false"
  >
    <el-alert title="此页仅核对可退明细，尚未保存退货单或办理退款。可退数量需在保存时再次核对。" type="info" :closable="false" show-icon />
    <p>来源销售单：{{ returnPreview.sourceNumber }}</p>
    <el-table :data="returnPreview.items" border max-height="420">
      <el-table-column prop="goodsName" label="商品" min-width="150" />
      <el-table-column prop="warehouseName" label="仓库" min-width="140" />
      <el-table-column prop="unit" label="单位" width="80" />
      <el-table-column prop="sourceQuantity" label="原销售数量" width="110" />
      <el-table-column prop="returned" label="已退数量" width="100" />
      <el-table-column prop="reserved" label="退货草稿占用" width="120" />
      <el-table-column prop="available" label="可退数量" width="100" />
      <el-table-column prop="tpt" label="可退价税合计" min-width="130" />
    </el-table>
    <p>可退金额（含税）：{{ returnPreview.actual }}；本次预览不会自动退款。</p>
    <template #actions>
      <el-button type="primary" @click="continueReturnDraft">继续填写退货草稿</el-button>
    </template>
  </DocumentPanel>
</template>

<script setup lang="ts">
import { useReviewThrottle } from '@/components/trade/useReviewThrottle'
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { ref, reactive, computed, watch, onBeforeUnmount, onMounted, getCurrentInstance } from 'vue'
import { ArrowDown } from '@element-plus/icons-vue'
import Customer from '@/components/goodSearchConpoent/Customer.vue'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import { Setting } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { nextTick } from 'vue'
import DocumentForm from '@/components/documentform/DocumentForm.vue'
import { useRouter } from 'vue-router'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import DocumentReviewStep from '@/components/trade/DocumentReviewStep.vue'
import { navigationEntries } from '@/utils/workspaceNavigation'
import Warehouse from '@/components/goodSearchConpoent/Warehouse.vue'
import { useCommonStore } from '@/stores/common'
import { useUserStore } from '@/stores/user'
import { requiredText, extractApiErrorMessage, validateFormWithFocus } from '@/utils/formValidation'

// 导入销售单API
import { saleOrderApi } from '@/apis/sales/order'
import type { SaleDocumentDetail, SaleDTO, SaleDetailItem, SaleReturnGenerateData } from '@/apis/sales/order/type'

import { receivingAmounts } from '@/utils/receivingAmounts'
import { saleEditorRows, saleEditorPayload } from '@/utils/saleDraft'
const loading = ref(false)
const saving = ref(false)
const { notice, waiting, rejected, reset: clearThrottle } = useReviewThrottle()
const loadError = ref('')
const currentDocument = ref<SaleDocumentDetail | null>(null)
const linkedOrder = computed(() => {
  const source = currentDocument.value?.header.source
  return !!source && source !== '0'
})
let documentSequence = 0
onBeforeUnmount(() => {
  documentSequence++
  currentDocument.value = null
})
const loadedSnapshot = ref('')
function editorSnapshot() {
  const form = documentFormRef.value?.formdata
  return JSON.stringify([header, customerId.value, tableData.value, form])
}
const hasUnsavedChanges = computed(() => !!loadedSnapshot.value && editorSnapshot() !== loadedSnapshot.value)
async function loadDocument() {
  clearThrottle()
  const sequence = ++documentSequence
  returnPreviewVisible.value = false
  returnPreview.value = null
  loadedSnapshot.value = ''
  currentDocument.value = null
  loadError.value = ''
  tableData.value = []
  if (!props.record?.id) { loadError.value = '请从已保存的销售单列表打开详情'; return }
  loading.value = true
  try {
    const response = await saleOrderApi.getDocument(String(props.record.id))
    if (sequence !== documentSequence || !props.visible) return
    if (response.code !== 10000 || !response.data) throw new Error(response.message || '销售单读取失败')
    if (String(response.data.header?.id) !== String(props.record.id)) throw new Error('销售单与所选单据不符，请重新打开')
    currentDocument.value = response.data
    const source = response.data.header
    header.frame = String(source.frame || '')
    customerId.value = String(source.customer || '')
    customerModel.value = { name: source.customerName || source.customer || '' }
    header.customerName = customerModel.value.name
    header.documentDate = String(source.time || '').slice(0, 10)
    header.documentNumber = String(source.number || '')
    isApproved.value = Number(source.examine) === 1
    isChecked.value = Number(source.check) === 1
    tableData.value = saleEditorRows(response.data)
    if (!linkedOrder.value && !isApproved.value && !isChecked.value) {
      tableData.value.push({ productName: '', productCode: '', goodsId: '', spec: '', attr: '', unit: '', warehouse: '', price: '', quantity: '', discount: 1, amount: '', taxRate: '', taxAmount: '', total: '', remark: '' })
    }
    rowPopoverVisible.value = tableData.value.map(() => false)
    await nextTick()
    if (sequence !== documentSequence || !props.visible) return
    const form = documentFormRef.value?.formdata
    if (form) {
      let logistics: any = source.logistics || ''
      try { logistics = JSON.parse(logistics) } catch { /* Legacy plain tracking number. */ }
      let files: any[] = []
      if (source.file) {
        try { const value = JSON.parse(source.file); files = Array.isArray(value) ? value : [] }
        catch { files = String(source.file).split(',').filter(Boolean).map(url => ({ url, name: url.split('/').pop() })) }
      }
      Object.assign(form, {
        documentCost: Number(source.total || 0), actualAmount: Number(source.actual || 0),
        receivedAmount: Number(source.money || 0), documentFee: Number(source.cost || 0),
        relatedPerson: source.people || '', relatedPersonName: source.peopleName || '',
        settlementAccount: source.account || '', settlementAccountName: source.accountName || '',
        logistics: typeof logistics === 'object' && logistics ? logistics : { key: 'auto', name: '自动识别', number: String(logistics || '') },
        documentAttachment: files.map(file => ({ ...file, status: 'success' })), remarks: source.data || ''
      })
    }
    await nextTick()
    if (sequence === documentSequence && props.visible) loadedSnapshot.value = editorSnapshot()
  } catch (error) {
    if (sequence === documentSequence) loadError.value = extractApiErrorMessage(error, '销售单读取失败，请重试')
  } finally { if (sequence === documentSequence) loading.value = false }
}

// 新增：核对状态
const isChecked = ref(false)

// 当前选中的行索引
const currentWarehouseIndex = ref<number | null>(null)
// 批量弹层控制
const batchWarehouseVisible = ref(false)

/** 切换某行的弹层显示状态 */
function toggleRowPopover(index: number) {
  // 先关闭其他行的弹层
  rowPopoverVisible.value = rowPopoverVisible.value.map(() => false)
  // 再切换当前行
  rowPopoverVisible.value[index] = !rowPopoverVisible.value[index]
}

// 核对 / 反核对
async function toggleCheck() { await reviewCommand(false) }

/** 单行选择确认 */
function handleWarehouseConfirm(selected: any) {
  if (!selected || currentWarehouseIndex.value === null) return
  const row = tableData.value[currentWarehouseIndex.value]
  row.warehouse = String(selected.warehouseId || selected.id || '')
  row.warehouseName = selected.warehouseName || selected.name || ''
  rowPopoverVisible.value[currentWarehouseIndex.value] = false
  ElMessage.success(`已选择仓库：${row.warehouse}`)
}

/** 批量选择确认 */
function handleBatchWarehouseSelect(selected: any) {
  if (!selected) return
  const selectedName = selected.name || selected.warehouseName || ''
  tableData.value.forEach((r) => {
    if (r.productName) { r.warehouse = String(selected.warehouseId || selected.id || ''); r.warehouseName = selectedName }
  })
  batchWarehouseVisible.value = false
  ElMessage.success(`已批量设置仓库：${selectedName}`)
}


/* 审核状态 */
const isApproved = ref(false)

// 审核/反审核
const toggleApprove = async () => { await reviewCommand(true) }
async function reviewCommand(audit: boolean) {
  if (waiting.value || loading.value || saving.value || loadError.value || !currentDocument.value) return
  if (hasUnsavedChanges.value) { ElMessage.warning('请先保存修改，再核对销售单'); return }
  const reviewed = currentDocument.value
  const id = String(reviewed.header.id)
  const version = reviewed.version
  const target = audit ? !isApproved.value : !isChecked.value
  if (audit && target && !isChecked.value) { ElMessage.warning('请先核对销售单'); return }
  try { await ElMessageBox.confirm(audit ? (target ? '审核将实际出库、登记应收并记录本单收款，是否继续？' : '反审核将撤销本单出库、收款和应收，是否继续？') : (target ? '确认商品、发货数量和收款金额无误？核对后还需审核才会出库。' : '反核对后可重新修改销售单，是否继续？'), '确认销售单操作', { type: 'warning' }) } catch { return }
  if (saving.value || loading.value || currentDocument.value !== reviewed || String(props.record?.id) !== id || !props.visible) return
  if (hasUnsavedChanges.value) { ElMessage.warning('确认期间内容发生变化，请先保存后重新核对'); return }
  clearThrottle()
  saving.value = true
  try {
    const response = audit ? await saleOrderApi.examineSales([id], target, version) : await saleOrderApi.checkSales([id], target, version)
    if (response.code !== 10000) throw new Error(response.message || '销售单操作失败')
    await loadDocument()
    emit('changed')
    if (loadError.value) { ElMessage.warning('操作已提交，请重新加载销售单确认状态'); return }
    ElMessage.success(audit ? (target ? '销售单已审核出库' : '销售单已反审核') : (target ? '销售单已核对' : '销售单已反核对'))
  } catch (error) {
    if (currentDocument.value !== reviewed || !props.visible) return
    const step = (target ? '' : '反') + (audit ? '审核' : '核对')
    if (!rejected(error, step)) ElMessage.error(extractApiErrorMessage(error, '操作失败，请重新打开单据核对'))
  }
  finally { saving.value = false }
}

const returnPreviewLoading = ref(false)
const returnPreviewVisible = ref(false)
const returnPreview = ref<SaleReturnGenerateData | null>(null)
const returnRouter = useRouter()
const openDocument = useDocumentNavigation()
const fromOrder = ['/sales-booking', '/sales-booking-report'].includes(openDocument.parentPath)
const fromReturn = ['/sales-return', '/sales-return-report'].includes(openDocument.parentPath)
const resumeReturn = computed(() => fromReturn && returnRouter.currentRoute.value.query.resumeReturn === '1')
const backLabel = computed(() => {
  if (fromOrder) return '返回销售订单'
  if (fromReturn) return resumeReturn.value ? '返回退货单' : '返回退货单列表'
  if (openDocument.embedded) return '返回来源页'
  return props.backLabel || '返回销售单列表'
})
const returnOrigin = computed(() => {
  if (openDocument.embedded) return
  const sale = returnRouter?.currentRoute?.value.query.sale
  if (!sale || sale !== props.record?.id) return
  const state = returnRouter.options.history.state
  if (typeof state.back === 'string' && state.fromReturn === state.back &&
    ['/sales-return', '/sales-return-report'].includes(state.back.split(/[?#]/)[0])) return state
})
function backToReturn() {
  if (!returnOrigin.value || saving.value || loading.value) return
  if (!isApproved.value && !isChecked.value && hasUnsavedChanges.value) {
    ElMessage.warning('请先保存销售单修改，再返回退货单')
    return
  }
  returnRouter.back()
}
async function refreshSale() {
  if (!props.visible || !currentDocument.value) return
  await loadDocument()
  emit('changed')
}
async function backToOrder() {
  if (!currentDocument.value || !linkedOrder.value || saving.value || loading.value) return
  if (hasUnsavedChanges.value) {
    ElMessage.warning('请先保存销售单修改，再返回来源订单')
    return
  }
  try {
    const failure = await openDocument({
      path: '/sales-booking', query: { orderId: String(currentDocument.value.header.source) }
    }, refreshSale)
    if (!failure && !openDocument.inPlace) innerVisible.value = false
  } catch (error) { ElMessage.error(extractApiErrorMessage(error, '无法打开来源订单，请重试')) }
}
async function continueReturnDraft() {
  const preview = returnPreview.value
  if (!preview) return
  if (resumeReturn.value) {
    returnPreviewVisible.value = false
    await openDocument.back()
    return
  }
  if (returnOrigin.value?.resumeReturn) return backToReturn()
  try {
    const failure = await openDocument({
      path: '/sales-return', query: { source: preview.source, sourceVersion: preview.sourceVersion }
    }, refreshSale)
    if (!failure) returnPreviewVisible.value = false
  } catch (error) { ElMessage.error(extractApiErrorMessage(error, '无法打开退货单，请重试')) }
}
async function generateSalesReturn() {
  if (loading.value || saving.value || returnPreviewLoading.value || !currentDocument.value || !isApproved.value) return
  if (hasUnsavedChanges.value) { ElMessage.warning('请先重新打开销售单核对'); return }
  const reviewed = currentDocument.value
  returnPreviewLoading.value = true
  returnPreview.value = null
  try {
    const response = await saleOrderApi.getGenerateReturnData(String(reviewed.header.id))
    if (!props.visible || currentDocument.value !== reviewed) return
    if (response.code !== 10000 || !response.data) throw new Error(response.message || '退货来源读取失败')
    if (response.data.source !== String(reviewed.header.id) || response.data.sourceVersion !== reviewed.version) throw new Error('来源销售单已变化，请重新打开后核对')
    returnPreview.value = response.data
    returnPreviewVisible.value = true
  } catch (error) { ElMessage.error(extractApiErrorMessage(error, '退货来源读取失败')) }
  finally { returnPreviewLoading.value = false }
}

/** 计算 el 内（纯文本）的光标位置 */
function getCaretPosition(el: HTMLElement): number {
  const sel = window.getSelection()
  if (!sel || sel.rangeCount === 0) return 0
  const range = sel.getRangeAt(0)
  const preRange = range.cloneRange()
  preRange.selectNodeContents(el)
  preRange.setEnd(range.endContainer, range.endOffset)
  return preRange.toString().length
}

/** 将光标设置到 el 的第 pos 个字符后 */
function setCaretPosition(el: HTMLElement, pos: number) {
  const selection = window.getSelection()
  if (!selection) return
  const range = document.createRange()
  // 确保有一个文本节点
  if (!el.firstChild) el.appendChild(document.createTextNode(''))
  const node = el.firstChild as Text
  const len = node.length
  const offset = Math.max(0, Math.min(pos, len))
  range.setStart(node, offset)
  range.collapse(true)
  selection.removeAllRanges()
  selection.addRange(range)
}

type EditableField = 'price' | 'quantity' | 'taxRate' | 'remark'

function onEditableInput(row: any, field: EditableField, e: Event) {
  const el = e.target as HTMLElement | null
  if (!el) return

  const caret = getCaretPosition(el)
  const raw = el.innerText ?? ''

  if (field === 'remark') {
    row.remark = raw
    // 备注不触发重算
    return
  }

  // 数值字段：清洗为数字/小数
  const cleaned = raw.replace(/[^\d.]/g, '')
  row[field] = cleaned

  // 只在内容变化时才重算（避免无谓渲染）
  recalculate(row)

  // 渲染完成后恢复光标
  nextTick(() => setCaretPosition(el, caret))
}

function onEditableBlur(row: any, field: EditableField, e: Event) {
  const el = e.target as HTMLElement | null
  if (!el) return
  const text = el.innerText ?? ''

  if (field === 'remark') {
    row.remark = text
    return
  }

  const num = parseFloat(text)
  // 失焦时把值规整为数值或空
  row[field] = Number.isFinite(num) ? String(num) : ''
  recalculate(row)
}
// 仓库选择变化时触发
function handleWarehouseChange(row: any) {
  // 更新当前行仓库数据
  row.warehouse = row.warehouse || ''
  // 触发计算
  recalculate(row)
  // 显示提示
  ElMessage.success(`已选择仓库：${row.warehouse}`)
}

// 从后端加载仓库列表
async function loadWarehouseList() {
  // try {
  //   const { data } = await axios.get('/api/warehouse/list') // ✅ 你的后端接口
  //   if (Array.isArray(data)) {
  //     warehouseOptions.value = data.map((item: any) => item.name || item)
  //   } else if (data?.data) {
  //     warehouseOptions.value = data.data.map((item: any) => item.name || item)
  //   }
  //   console.log('✅ 仓库数据已加载：', warehouseOptions.value)
  // } catch (err) {
  //   console.error('❌ 仓库数据加载失败：', err)
  //   ElMessage.error('获取仓库列表失败')
  // }
}

// 页面加载时获取仓库数据与组织树
onMounted(async () => {
  loadWarehouseList()
  if (!header.frame) {
    header.frame = '0'
  }
})
// ① 先定义表格数据
const tableData = ref<Record<string, any>[]>([])

// ② 然后根据表格的行数，初始化一模一样长度的弹层可见性数组
const rowPopoverVisible = ref<boolean[]>(tableData.value.map(() => false))
// ====== 列显隐（设置⚙）======
const showColumnSetting = ref(false)
const columnLabels: Record<string, string> = {
  productName: '商品名称',
  productCode: '商品编号',
  spec: '规格型号',
  attr: '辅助属性',
  unit: '单位',
  warehouse: '仓库',
  price: '单价',
  quantity: '数量',
  amount: '金额',
  taxRate: '税率(%)',
  taxAmount: '税额',
  total: '价税合计',
  remark: '备注信息'
}
const checkedColumns = ref<string[]>(Object.keys(columnLabels))
const visibleColumns = reactive<Record<string, boolean>>({})
watch(
  checkedColumns,
  (val) => {
    for (const k in columnLabels) visibleColumns[k] = val.includes(k)
  },
  { immediate: true }
)


// ====== 批量设置：仓库 ======
const showWarehouseBatch = ref(false)
const batchWarehouse = ref<string>('')
function applyWarehouseBatch() {
  if (!batchWarehouse.value) return
  tableData.value.forEach((r) => {
    if (r.productName) r.warehouse = batchWarehouse.value
  })
  showWarehouseBatch.value = false
  ElMessage.success('批量设置仓库完成')
}

// ====== 批量设置：税率 ======
const showTaxBatch = ref(false)
const batchTax = ref<number | null>(null)
function applyTaxBatch() {
  if (batchTax.value == null) return
  tableData.value.forEach((r: any) => {
    if (r.productName) r.taxRate = Number(batchTax.value)
    recalculate(r)
  })
  showTaxBatch.value = false
  ElMessage.success('批量设置税率完成')
}

// ====== 金额/税额/合计 计算 ======
function recalculate(row: any) {
  const price = parseFloat(row.price) || 0
  const discount = Number(row.discount ?? 1)
  const qty = parseFloat(row.quantity) || 0
  const rate = parseFloat(row.taxRate) || 0

  // 计算金额、税额、总计
  if (linkedOrder.value) {
    const {net, actual} = receivingAmounts(price, qty, (10000-Math.round(discount*10000))/100, rate)
    row.amount=net
    row.taxAmount=+(actual-net).toFixed(4)
    row.total=actual
    updateStatusBar()
    return
  }
  row.amount = +(price * qty * discount).toFixed(4)
  row.taxAmount = +((row.amount * rate) / 100).toFixed(4)
  row.total = +(row.amount + row.taxAmount).toFixed(4)

  // 计算完后立即刷新状态栏
  updateStatusBar()
}
// === 状态栏更新 ===
function updateStatusBar() {
  // 重新计算总条数和总合计
  const validRows = tableData.value.filter((r) => r.productName)
  const totalCount = validRows.length
  const totalSum = validRows.reduce((sum, r) => sum + (Number(r.total) || 0), 0)

  console.log(`状态栏已更新：总条数=${totalCount}，总合计=${totalSum.toFixed(2)}`)
}

// ====== OperationPopTable -> 表格 的回填（不影响你 ag-grid 的 handleProductConfirm）======
function handleTableProductConfirm(selected: any[]) {
  if (!selected || selected.length === 0 || currentRowIndex.value === null) {
    showProductPopup.value = false
    return
  }
  const position = currentRowIndex.value
  const warehouse = tableData.value[position]?.warehouse || ''
  const rows = selected.map(product => {
    const row = { goodsId: String(product.id || ''), productName: product.name || '', productCode: product.code || '',
      spec: product.model || '', attr: product.selectedAttr || '', unit: product.unit || '', warehouse,
      price: product.salePrice ?? product.sell ?? 0, quantity: product.quantity ?? 1, discount: 1,
      taxRate: product.taxRate ?? 13, amount: 0, taxAmount: 0, total: 0, remark: '' }
    recalculate(row)
    return row
  })
  tableData.value.splice(position, 1, ...rows)
  if (tableData.value[tableData.value.length - 1]?.productName) tableData.value.push({ productName: '', goodsId: '', warehouse: '', price: '', quantity: '', taxRate: '', remark: '' })
  rowPopoverVisible.value = tableData.value.map(() => false)
  showProductPopup.value = false

}
// 点击"操作"按钮
function openProductPopup(index: number) {
  currentRowIndex.value = index
  showProductPopup.value = true
}

// 删除行
function deleteRow(index: number) {
  tableData.value.splice(index, 1)

  // 👇 同步把这一行的 popover 状态也删掉
  rowPopoverVisible.value.splice(index, 1)

  ElMessage.success('已删除该行')
}

// 商品弹窗控制
const showProductPopup = ref(false)
const currentRowIndex = ref<number | null>(null)

const purchaseBookFields = [
  'documentCost', // 单据金额
  'actualAmount', // 实际金额
  'receivedAmount', //实收金额
  'documentFee', // 单据费用
  'settlementAccount', // 结算账户
  'relatedPerson', // 关联人员
  'logistics', // 物流信息
  'documentAttachment', // 单据附件
  'remarks' // 备注信息
]

/* props & emits */
interface Props {
  visible: boolean
  record?: any
  backLabel?: string
}
const props = defineProps<Props>()
const emit = defineEmits(['update:visible', 'changed'])

/* v-model:visible */
const innerVisible = computed({
  get: () => props.visible,
  set: (v) => emit('update:visible', v)
})

/* 客户组件 */
const customerModel = ref({ name: '' })
const customerId = ref('')
const headerFormRef = ref<FormInstance>()
const headerFormSectionRef = ref<HTMLElement>()
const documentFormRef = ref<InstanceType<typeof DocumentForm> | null>(null)
const documentFormSectionRef = ref<HTMLElement>()
const commonStore = useCommonStore()
const orgTreeError = ref('')
async function loadOrgOptions() {
  orgTreeError.value = ''
  try { await commonStore.loadOrgTree(true) }
  catch (error) { orgTreeError.value = error instanceof Error ? error.message : '组织列表加载失败，请重试' }
}
const userStore = useUserStore()

const orgTreeProps = { value: 'id', label: 'name', children: 'children' }
const orgTreeOptions = computed(() => commonStore.orgTree)

const header = reactive({
  frame: '',
  documentDate: '',
  documentNumber: '',
  customerName: ''
})

const headerFormRules: FormRules = {
  frame: [requiredText('请选择所属组织', 'change')],
  customerName: [requiredText('请选择客户', 'change')],
  documentDate: [requiredText('请选择单据日期', 'change')],
  documentNumber: [requiredText('单据编号未生成，请重新开单', 'blur')]
}

const formatOrderDateTime = (dateString?: string) => {
  if (!dateString) return ''
  return dateString.includes('T') ? dateString : `${dateString}T00:00:00`
}

watch(
  () => customerModel.value.name,
  (name) => {
    header.customerName = name || ''
  }
)

watch(() => props.visible ? props.record?.id : undefined, value => {
  if (value) { void loadOrgOptions(); void loadDocument() }
  else { documentSequence++; loading.value = false; returnPreviewVisible.value = false }
}, { immediate: true })

// 客户选择对话框
const showCustomerDialog = ref(false)

// 处理客户搜索
function handleCustomerSearch(params: any) {
  if (params && typeof params === 'object') {
    const name = params.name || params.customerName || ''
    customerModel.value = { ...customerModel.value, name: name || '' }
    header.customerName = name || ''
    customerId.value = String(params.customerId || params.id || '')
  }
  showCustomerDialog.value = false
  headerFormRef.value?.validateField('customerName')
}

// 清除客户
function handleClearCustomer() {
  customerModel.value = { name: '' }
  header.customerName = ''
  customerId.value = ''
}

// 总条数和总合计（状态栏数据）
const totalCount = computed(() => {
  if (!tableData.value || !Array.isArray(tableData.value)) return 0
  return tableData.value.filter((r: any) => r && r.productName && r.quantity > 0).length
})

const totalSum = computed(() => {
  if (!tableData.value || !Array.isArray(tableData.value)) return '0.00'
  const sum = tableData.value
    // 只统计有商品的行
    .filter((r) => r && r.productName)
    // 累加每一行的价税合计
    .reduce((acc, r) => acc + (Number(r.total) || 0), 0)

  return (sum || 0).toFixed(4)
})

/* 底部表单 */
const footer = reactive({
  documentCost: '0',
  actualAmount: '0',
  relatedPerson: '',
  arrivalDate: '',
  logistics: '',
  remark: ''
})

function prepareDocumentFormBeforeSave() {
  const formdata = documentFormRef.value?.formdata
  if (!formdata) return

  const total = parseFloat(totalSum.value) || 0
  if (formdata.documentCost == null || String(formdata.documentCost).trim() === '') {
    formdata.documentCost = total
  }
  if (formdata.actualAmount == null || String(formdata.actualAmount).trim() === '') {
    formdata.actualAmount = total
  }
  if (formdata.documentFee == null || String(formdata.documentFee).trim() === '') {
    formdata.documentFee = 0
  }
  if (formdata.receivedAmount == null || String(formdata.receivedAmount).trim() === '') {
    formdata.receivedAmount = 0
  }
}

/* 保存 */
watch(totalSum, value => {
  const form = documentFormRef.value?.formdata
  if (form) form.actualAmount = Number(value)
})
const documentNetAmount = computed(() => tableData.value.reduce((sum, line) => sum + Number(line.amount || 0), 0))
const receiptAccess = computed(() => navigationEntries(userStore.menus, path => path === '/receipt-order').length > 0)
const canReceive = computed(() => {
  const doc = currentDocument.value?.header
  return !!doc?.id && !!doc.customer && Number(doc.examine) === 1 && doc.nucleus != null &&
    [0, 1].includes(Number(doc.nucleus)) && Number(doc.actual) > Number(doc.money)
})
const receiptStatus = computed(() => {
  const status = Number(currentDocument.value?.header.nucleus)
  if (status === 2) return '本单已结清'
  if (!canReceive.value) return '请核对应收记录'
  return status === 1 ? '已部分收款，收到余款后继续登记' : '收到货款后请登记收款'
})
async function toReceipt() {
  if (!canReceive.value || !receiptAccess.value || loading.value || saving.value || returnPreviewLoading.value || !currentDocument.value) return
  try {
    const failure = await openDocument({
      path: '/receipt-order', query: { sale: String(currentDocument.value.header.id) }
    }, refreshSale)
    if (!failure && !openDocument.inPlace) innerVisible.value = false
  } catch (error) { ElMessage.error(extractApiErrorMessage(error, '无法打开收款单，请重试')) }
}
async function save(): Promise<boolean> {
  if (saving.value || loading.value || !currentDocument.value || isApproved.value || isChecked.value) return false
  saving.value = true
  try {
    if (!(await validateFormWithFocus(headerFormRef.value)).valid) return false
    const form = documentFormRef.value?.formdata
    if (!form) throw new Error('单据表单尚未加载，请重试')
    const payload = saleEditorPayload(currentDocument.value, header, customerId.value, tableData.value, form)
    const response = await saleOrderApi.updateSale(payload)
    if (response.code !== 10000) throw new Error(response.message || '销售单修改失败')
    await loadDocument()
    if (loadError.value) { ElMessage.warning('修改已保存，但重新读取失败，请重试加载'); return false }
    ElMessage.success('修改已保存，请核对销售单')
    emit('changed')
    return true
  } catch (error) { ElMessage.error(extractApiErrorMessage(error, '修改失败，请重试')); return false }
  finally { saving.value = false }
}

</script>
<style scoped>
:deep(.el-icon svg) {
  width: 16px;
  height: 16px;
  fill: currentColor; /* 继承字体颜色 */
}

/* 特别让危险删除按钮也保持黑白 */
:deep(.el-button.is-text.el-button--danger) {
  color: #333;
}
:deep(.el-button.is-text.el-button--danger:hover) {
  color: #000;
  background-color: #f5f5f5;
}
:deep(.el-button.is-text) {
  border: none;
  box-shadow: none;
  padding: 4px;
  color: #444;
}

:deep(.el-button.is-text:hover) {
  background-color: #eee;
}

.flex-center {
  display: flex;
  align-items: center;
  justify-content: center;
}
.table-wrapper {
  height: 500px; /* 固定表格区域高度，可按你页面布局调整，比如 400~500px */
  overflow-y: auto; /* 超出时出现纵向滚动条 */
  border: 1px solid #ebeef5; /* 与 el-table 边框融合 */
  border-radius: 4px;
  background-color: white;
}
.editable-cell {
  min-height: 32px;
  line-height: 32px;
  text-align: center;
  border: none;
  outline: none;
  background-color: transparent;
  padding: 0;
  font-size: 14px;
  color: #303133;
}
/* 单个表单项 */
.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

/* 表单标签 */
.form-label {
  font-size: 13px;
  color: #606266;
  font-weight: 500;
  white-space: nowrap;
}

/* 客户输入框 */
.customer-input {
  width: 240px;
}

.customer-input :deep(.el-input__inner) {
  cursor: pointer;
}

/* 单据日期 */
.date-input {
  width: 160px;
}

/* 单据编号 */
.number-input {
  width: 180px;
}

.toolbar {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  flex-shrink: 0;
  border-bottom: 1px solid #ebeef5;
}
.toolbar .left,
.toolbar .right {
  display: flex;
  flex-wrap: wrap;
  min-width: 0;
  max-width: 100%;
  align-items: flex-start;
  gap: 16px;
}

.document-form-section {
  scroll-margin-top: 16px;
}

.header-form {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  min-width: 0;
  max-width: 100%;
}
.header-form .el-form-item {
  margin: 0;
  max-width: 100%;
}
.header-form .org-select {
  width: 200px;
}
.square-btn {
  width: 36px;
  height: 30px;
  border: 1px solid #dcdfe6;
}
.ml8 {
  margin-left: 8px;
}

/* 分割线 */
.divider {
  border-top: 1px solid #ebeef5;
}

/* 主体部分（表格 + 底部） */
.main {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: #fff;
}

/* 表格区域（自动占满剩余空间） */
.table-wrap {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-bottom: 1px solid #ebeef5;
}
/* el-table 区域允许滚动 */
.table-wrap :deep(.el-table) {
  width: 100%;
  min-height: 150px;
}

/* 表格底部统计栏 */
.table-footer {
  text-align: right;
  padding: 6px 16px;
  border-top: 1px solid #ebeef5;
  background: #f9fafb;
  font-size: 13px;
  color: #606266;
}
/* 状态栏固定在表格底部 */
.grid-status {
  flex-shrink: 0;
  border-top: 1px solid #ebeef5;
  background: #fafafa;
  text-align: left;
  padding: 6px 16px;
  font-size: 13px;
  color: #606266;
}
/* 底部表单固定底部 */
.footer-form,
:deep(.document-form) {
  flex-shrink: 0;
  border-top: 1px solid #ebeef5;
  padding: 12px 16px;
  background: #f9fafb;
}

.footer-form .row {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 12px;
}
.footer-form .cell--wide {
  grid-column: 1 / -1;
}
/* 统一输入框高度 */
.footer-form :deep(.el-input__wrapper) {
  height: 36px;
}

</style>
