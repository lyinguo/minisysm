<template>
  <DocumentPanel v-if="innerVisible" v-show="!returnSourceOpen" class="po-detail-dialog" :data-receipt-id="currentDocument?.header.id" title="采购单详情"
    :back="backLabel" :busy="saving || attachmentBusy" :dirty="hasUnsavedChanges"
    @close="innerVisible = false">
    <el-alert v-if="loadError" type="error" :closable="false" show-icon><template #title>{{ loadError }}</template><el-button @click="loadDocument">重新加载</el-button></el-alert>
    <el-alert v-if="saveError" type="error" :title="saveError" :closable="false" show-icon><el-button @click="loadDocument">重新加载单据</el-button></el-alert>
    <DocumentReviewStep v-if="currentDocument && !loading && !loadError" purchase
      :approved="isApproved" :settled="outstanding === 0" :confirmed="!!currentDocument.header.postingConfirmed" :checked="isChecked" :dirty="hasUnsavedChanges" :busy="saving || attachmentBusy"
      @save="handleSave" @check="toggleCheck" @audit="toggleApprove">
      <template #posted>
        <el-alert v-if="currentDocument.header.paymentRestriction" type="warning" :closable="false" :title="currentDocument.header.paymentRestriction" />
        <strong v-if="currentDocument.header.postingConfirmed">已入库 · {{ outstanding > 0 ? '本单待付 ' + outstanding.toFixed(4) + ' 元' : outstanding === 0 ? '本单已结清' : '请核对核销金额' }}</strong>
        <strong v-else>已审核 · 请先核实入库记录</strong>
        <template v-if="paymentAccess">
          <el-button v-if="canPay" type="primary" :disabled="saving || attachmentBusy" @click="toPayment()">按本单付款</el-button>
          <el-button v-for="line in payments" :key="line.source" type="primary" link :disabled="saving || attachmentBusy" @click="toPayment(line.source)">
            查看付款单 {{ line.sourceNumber }} · {{ Number(line.money).toFixed(4) }} 元
          </el-button>
        </template>
        <span v-else-if="canPay">请联系财务按本单付款。</span>
        <span v-if="payments.length">如需撤销入库，请先反审核关联付款单。</span>
      </template>
    </DocumentReviewStep>
    <!-- 顶部工具栏 -->
    <div class="toolbar">
      <div class="left">
        <!-- 方形三点按钮 -->
        <el-popover
          placement="bottom-start"
          trigger="click"
          popper-class="supplier-pop"
          width="800"
        >
          <template #reference>
            <el-button plain class="square-btn party-selector" :disabled="readOnly">
              <el-icon><Search /></el-icon><span>{{ supplierName || '选择供应商' }}</span>
            </el-button>
          </template>
          <!-- 供应商搜索组件 -->
          <Supplier @search="handleSupplierSearch" />
        </el-popover>

        <!-- 单据日期 -->
        <el-form-item label="单据日期" class="compact-item">
          <el-date-picker
            v-model="header.documentDate"
            :disabled="readOnly"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width: 200px"
          />
        </el-form-item>

        <!-- 单据编号 -->
        <el-form-item label="单据编号" class="compact-item">
          <el-input
            readonly :title="header.documentNumber" :model-value="header.documentNumber"
            placeholder="自动生成"
            style="width: 240px"
          />
        </el-form-item>
      </div>

      <div v-if="currentDocument && !loading && !loadError && isApproved" class="right">
        <el-button :loading="returnSourceLoading" :disabled="saving || attachmentBusy || currentDocument.header.postingConfirmed === false" @click="generateTo('purchaseReturn')">查看可退明细</el-button>
        <el-button :loading="saving" :disabled="saving || attachmentBusy || currentDocument.header.postingConfirmed === false || !!payments.length" @click="toggleApprove">反审核</el-button>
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
          <el-table-column v-if="!isApproved && !isChecked" label="操作" width="100" align="center">
            <template #default="scope">
              <el-button
                v-if="!scope.row.productName"
                :disabled="readOnly"
                type="primary" link
                @click="openProductPopup(scope.$index)"
              >
                添加商品
              </el-button>
              <el-button v-else type="text" size="small" :disabled="readOnly" @click="deleteRow(scope.$index)">
                移除
              </el-button>
            </template>
          </el-table-column>

          <el-table-column v-if="visibleColumns.productName" prop="productName" label="商品名称" align="center" min-width="180" />
          <el-table-column
            v-if="visibleColumns.productCode"
            prop="productCode"
            label="商品编号"
            min-width="170"
            align="center"
          />
          <el-table-column v-if="visibleColumns.spec" prop="spec" label="规格型号" align="center" min-width="130" />
          <el-table-column v-if="visibleColumns.attr" prop="attr" label="辅助属性" align="center" min-width="120" />
          <el-table-column v-if="visibleColumns.unit" prop="unit" label="单位" align="center" min-width="90" />

          <!-- 仓库（表头带🔁批量按钮） -->
          <el-table-column v-if="visibleColumns.warehouse" label="仓库" align="center" min-width="180">
            <template #header>
              <div class="flex-center">
                <span>仓库</span>
                <!-- 批量选择按钮：打开批量仓库选择弹层 -->
                <el-popover v-if="!readOnly"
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
              <span v-if="readOnly">{{ scope.row.warehouseName || scope.row.warehouse }}</span>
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
          <el-table-column v-if="visibleColumns.batch" label="批次" width="140"><template #default="{ row }"><el-input v-if="row.productName" v-model="row.batch" :disabled="readOnly" placeholder="批次号" /></template></el-table-column>
          <el-table-column v-if="visibleColumns.mfd" label="生产日期" width="170"><template #default="{ row }"><el-date-picker v-if="row.productName" v-model="row.mfd" type="date" value-format="YYYY-MM-DD" :disabled="readOnly" style="width:145px" /></template></el-table-column>
          <el-table-column v-if="visibleColumns.serialText" label="序列号" width="220"><template #default="{ row }"><el-input v-if="row.productName" v-model="row.serialText" :disabled="readOnly" placeholder="多个序列号用逗号分隔" /></template></el-table-column>
          <el-table-column v-if="visibleColumns.effectiveDiscount" label="折扣(%)" align="center" width="110">
            <template #default="{ row }"><div :contenteditable="!readOnly" class="editable-cell" @input="onEditableInput(row, 'effectiveDiscount', $event)" @blur="onEditableBlur(row, 'effectiveDiscount', $event)">{{ row.effectiveDiscount || 0 }}</div></template>
          </el-table-column>
          <el-table-column label="单价" align="center" min-width="120">
            <template #default="{ row }">
              <div
                :contenteditable="!readOnly"
                class="editable-cell"
                @input="onEditableInput(row, 'price', $event)"
                @blur="onEditableBlur(row, 'price', $event)"
              >
                {{ row.price || '' }}
              </div>
            </template>
          </el-table-column>

          <!-- 数量 -->
          <el-table-column label="数量" align="center" min-width="110">
            <template #default="{ row }">
              <div
                :contenteditable="!readOnly"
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
          <el-table-column label="税率(%)" align="center" min-width="125">
            <!-- 表头：标题 + 批量按钮 -->
            <template #header>
              <div class="flex-center">
                <span>税率(%)</span>
                <el-button v-if="!readOnly" type="primary" link @click="showTaxBatch = true">
                  统一设置
                </el-button>
              </div>
            </template>

            <!-- 单行编辑 -->
            <template #default="{ row }">
              <div
                :contenteditable="!readOnly"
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
          <el-table-column label="备注信息" align="center" min-width="180">
            <template #default="{ row }">
              <div
                :contenteditable="!readOnly"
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

        <!-- 商品选择弹窗 -->
        <OperationPopTable
          v-if="showProductPopup"
          @confirm="handleTableProductConfirm"
          @close="showProductPopup = false"
        />

        <!-- 状态栏 -->
        <div class="grid-status">
          <span class="status-item">总条数: {{ totalCount }}</span>
          <span class="status-item">总合计: {{ totalSum }}</span>
          <el-tag v-if="isApproved" type="success">已审核</el-tag>
        </div>
      </div>

      <div class="divider"></div>

      <!-- 底部表单 -->
      <DocumentForm ref="documentFormRef" :fields="purchaseBookFields" :amount="documentNetAmount" :amount-precision="4" :computed-amounts="true" :disabled="readOnly" :readonly-fields="['documentFee']" :optional-fields="['relatedPerson', 'logistics', ...((Number(documentFormRef?.formdata.paidAmount) || 0) > 0 ? [] : ['settlementAccount'])]" />
      <PurchaseOrderAttachments v-if="currentDocument" :key="String(currentDocument.header.id)" :order-id="String(currentDocument.header.id)" :version="currentDocument.version" :items="currentDocument.attachments || []" :disabled="readOnly || hasUnsavedChanges" :legacy="!!currentDocument.header.file && currentDocument.header.file !== '[]'" document-name="采购单" :api="purchaseAttachmentApi" @updated="attachmentUpdated" @busy="attachmentBusy = $event" />
    </div>

  </DocumentPanel>
  <PurchaseReturnSourceDialog v-model="returnSourceOpen" :source="returnSource" :loading="returnSourceLoading" :error="returnSourceError" @continue="continueReturn" />
</template>

<script setup lang="ts">
import { ref, computed, reactive, watch, onMounted, nextTick } from 'vue'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import DocumentReviewStep from '@/components/trade/DocumentReviewStep.vue'
import { useUserStore } from '@/stores/user'
import { navigationEntries } from '@/utils/workspaceNavigation'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Setting } from '@element-plus/icons-vue'
import Supplier from '@/components/goodSearchConpoent/Supplier.vue'
import PurchaseReturnSourceDialog from '../return/PurchaseReturnSourceDialog.vue'
import { purchaseReturnSourceApi } from '@/apis/purchase/returnSource'
import type { PurchaseReturnSource } from '@/apis/purchase/returnSource'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import Warehouse from '@/components/goodSearchConpoent/Warehouse.vue'
import DocumentForm from '@/components/documentform/DocumentForm.vue'
import PurchaseOrderAttachments from '../booking/PurchaseOrderAttachments.vue'
import type { PurchaseOrderAttachmentResult } from '@/apis/purchase/PurchaseBooking/order'
import { PurchaseNoteAPI } from '@/apis/purchase/purchaseOrder'
import type { PurchaseDocument } from '@/apis/purchase/purchaseOrder/type'
import { purchaseEditorRows, purchaseEditorPayload, recalculatePurchaseRow } from '@/utils/purchaseDraft'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
const purchaseAttachmentApi={
  uploadAttachment:(id:string,version:string,file:File)=>PurchaseNoteAPI.uploadAttachment(id,version,file),
  removeAttachment:(id:string,fileId:string,version:string)=>PurchaseNoteAPI.removeAttachment(id,fileId,version),
  downloadAttachment:(id:string,fileId:string)=>PurchaseNoteAPI.downloadAttachment(id,fileId)
}

interface Props {
  visible: boolean
  record?: any
  backLabel?: string
}

const props = withDefaults(defineProps<Props>(), {
  visible: false,
  backLabel: '返回采购单列表',
  record: null
})

const emit = defineEmits<{
  'update:visible': [value: boolean]
  changed: []
}>()

/* v-model:visible */
const innerVisible = computed({
  get: () => props.visible,
  set: (v) => emit('update:visible', v)
})

/* 供应商组件 */
const supplierModel = ref<Record<string, any>>({})
const supplierId = ref('')
const supplierName = ref('')
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
const saveError = ref('')
const currentDocument = ref<PurchaseDocument | null>(null)
const attachmentBusy = ref(false)
function attachmentUpdated(result:PurchaseOrderAttachmentResult){
  if(!currentDocument.value)return
  currentDocument.value.version=result.version
  currentDocument.value.attachments=result.items
  emit('changed')
}
const savedSnapshot = ref<string | null>(null)
function editableSnapshot() {
  return JSON.stringify({header,supplier:supplierId.value,rows:tableData.value.filter(row=>row.productName),form:documentFormRef.value?.formdata})
}
const hasUnsavedChanges = computed(()=>savedSnapshot.value!==null && editableSnapshot()!==savedSnapshot.value)
const documentFormRef = ref<InstanceType<typeof DocumentForm> | null>(null)
let documentSequence = 0
const header = reactive({
  documentDate: '',
  documentNumber: ''
})

/* 处理供应商搜索 */
const handleSupplierSearch = (params: any) => {
  if (params && typeof params === 'object') {
    const name = params.name || params.supplierName || ''
    if (readOnly.value) return
    supplierModel.value = params
    supplierId.value = String(params.id || params.supplierId || params.key || '')
    supplierName.value = String(params.name || params.supplierName || '')
    console.log('选中的供应商:', params)
  }
}



/* 审核状态 */
const isApproved = ref(false)
const toggleApprove = async () => {
  if (loading.value || saving.value || attachmentBusy.value || !currentDocument.value || loadError.value) return
  if (hasUnsavedChanges.value) { saveError.value='请先保存修改，再核对并审核'; return }
  const reviewed=currentDocument.value
  const audited = !isApproved.value
  if (audited && !isChecked.value) { ElMessage.warning('请先保存并核对采购单'); return }
  try {
    await ElMessageBox.confirm(audited ? '审核后将实际入库、扣减本单付款并登记应付，是否继续？' : '反审核将撤销本单入库、付款和应付；库存已被使用或存在后续关联时会拒绝。是否继续？', audited ? '审核采购单' : '反审核采购单', { type: 'warning' })
  } catch { return }
  if (!props.visible || saving.value || attachmentBusy.value || currentDocument.value !== reviewed || String(props.record?.id) !== String(reviewed.header.id)) return
  if (hasUnsavedChanges.value) { saveError.value='确认期间内容发生变化，请先保存后重新核对'; return }
  saving.value = true; saveError.value = ''
  try {
    const response = await PurchaseNoteAPI.audit([String(reviewed.header.id)], audited, reviewed.version)
    if (response.code !== 10000) throw new Error(response.message || '审核状态修改失败')
    if (!await loadDocument()) throw new Error('操作已提交，读取最新状态失败，请重新加载单据')
    emit('changed')
    ElMessage.success(audited ? '采购单已审核入账' : '采购单已反审核')
  } catch (error) { saveError.value = extractErrorMessage(error); ElMessage.error(saveError.value) }
  finally { saving.value = false }
}
const isChecked = ref(false)
const toggleCheck = async () => {
  if (loading.value || saving.value || attachmentBusy.value || isApproved.value || !currentDocument.value || loadError.value) return
  if (hasUnsavedChanges.value) { saveError.value='请先保存修改，再核对'; return }
  const reviewed=currentDocument.value
  const checked = !isChecked.value
  try {
    await ElMessageBox.confirm(checked ? '确认商品、到货数量和付款金额无误？核对后还需审核才会入库。' : '反核对后可以继续编辑采购草稿，是否继续？', checked ? '核对采购单' : '反核对采购单', { type: 'warning' })
  } catch { return }
  if (!props.visible || saving.value || attachmentBusy.value || currentDocument.value !== reviewed || String(props.record?.id) !== String(reviewed.header.id)) return
  if (hasUnsavedChanges.value) { saveError.value='确认期间内容发生变化，请先保存后重新核对'; return }
  saving.value = true; saveError.value = ''
  try {
    const response = await PurchaseNoteAPI.check([String(reviewed.header.id)], checked, reviewed.version)
    if (response.code !== 10000) throw new Error(response.message || '核对状态修改失败')
    if (!await loadDocument()) throw new Error('操作已提交，读取最新状态失败，请重新加载单据')
    emit('changed')
    ElMessage.success(checked ? '采购单已核对' : '采购单已反核对')
  } catch (error) { saveError.value = extractErrorMessage(error); ElMessage.error(saveError.value) }
  finally { saving.value = false }
}
const readOnly = computed(() => loading.value || saving.value || attachmentBusy.value || !!loadError.value || !currentDocument.value || isApproved.value || isChecked.value)

/* Validate the persisted source instead of transferring editable rows through browser storage. */
const returnSourceOpen = ref(false), returnSourceLoading = ref(false), returnSourceError = ref('')
const returnSource = ref<PurchaseReturnSource | null>(null)
const openDocument = useDocumentNavigation()
async function refreshAfterReturn() {
  if (props.visible && await loadDocument()) emit('changed')
}
const user = useUserStore()
const paymentAccess = computed(() => navigationEntries(user.menus, path => path === '/payment-order').length > 0)
const payments = computed(() => (currentDocument.value?.settlements || []).filter(line => line.type === 'omy'))
const outstanding = computed(() => {
  const doc = currentDocument.value
  if (!doc || !Array.isArray(doc.settlements)) return NaN
  const paid = doc.settlements.reduce((sum, line) => sum + Math.round(Number(line.money) * 10000), 0)
  return (Math.round(Number(doc.header.actual) * 10000) - paid) / 10000
})
const canPay = computed(() => currentDocument.value?.header.postingConfirmed === true &&
  !currentDocument.value.header.paymentRestriction && outstanding.value > 0)
async function toPayment(payment?: string) {
  const doc = currentDocument.value
  if (!doc || !paymentAccess.value || !isApproved.value || saving.value || loading.value || attachmentBusy.value) return
  if (!payment && !canPay.value) return
  const query = payment ? { payment } : { purchase: String(doc.header.id) }
  try {
    const failure = await openDocument({ path: '/payment-order', query }, refreshAfterReturn)
    if (!failure && !openDocument.inPlace) innerVisible.value = false
  } catch (err) { saveError.value = extractErrorMessage(err) }
}
let returnSourceSequence = 0
async function continueReturn(id: string, version: string) {
  if (returnSourceLoading.value || returnSourceError.value || !returnSourceOpen.value || !innerVisible.value) return
  if (returnSource.value?.source !== id || returnSource.value?.sourceVersion !== version || currentDocument.value?.header.id !== id || currentDocument.value?.version !== version || !isApproved.value || hasUnsavedChanges.value) {
    returnSourceError.value = '采购单已变化，请重新打开详情并核对退货来源'; return
  }
  returnSourceLoading.value = true
  try {
    const failure = await openDocument({ path: '/purchase-return', query: { source: id, sourceVersion: version } }, refreshAfterReturn)
    if (!failure) {
      returnSourceOpen.value = false
      if (!openDocument.inPlace) innerVisible.value = false
    }
  }
  catch (error) { returnSourceError.value = extractErrorMessage(error) }
  finally { returnSourceLoading.value = false }
}
watch(innerVisible, visible => { if (!visible) { returnSourceSequence++; returnSourceOpen.value = false; returnSourceLoading.value = false; returnSource.value = null } })
watch(() => currentDocument.value?.header.id, () => { returnSourceSequence++; returnSourceOpen.value = false; returnSourceLoading.value = false; returnSource.value = null })
async function generateTo(_type: 'purchaseReturn') {
  if (loading.value || saving.value || attachmentBusy.value || loadError.value || returnSourceLoading.value || !currentDocument.value || !isApproved.value) return
  if (hasUnsavedChanges.value) { ElMessage.warning('请先保存修改，并重新打开核对原采购单'); return }
  const id = String(currentDocument.value.header.id), reviewed = currentDocument.value.version, sequence = ++returnSourceSequence
  returnSourceOpen.value = true; returnSourceLoading.value = true; returnSourceError.value = ''; returnSource.value = null
  try {
    const data = await purchaseReturnSourceApi.preview(id)
    if (sequence !== returnSourceSequence || !returnSourceOpen.value || !innerVisible.value || String(currentDocument.value?.header.id) !== id) return
    if (hasUnsavedChanges.value || currentDocument.value?.version !== reviewed || data.sourceVersion !== reviewed) throw new Error('原采购单已变化，请关闭详情并重新打开核对后再查看退货来源')
    returnSource.value = data
  } catch (error) { if (sequence === returnSourceSequence) returnSourceError.value = extractErrorMessage(error) }
  finally { if (sequence === returnSourceSequence) returnSourceLoading.value = false }
}
// 表格数据
const tableData = ref<Record<string, any>[]>([])

// 根据表格的行数，初始化弹层可见性数组
const rowPopoverVisible = ref<boolean[]>(tableData.value.map(() => false))

// 当前选中的行索引（仓库选择）
const currentWarehouseIndex = ref<number | null>(null)
// 批量弹层控制
const batchWarehouseVisible = ref(false)

// 列显隐
const showColumnSetting = ref(false)
const columnLabels: Record<string, string> = {
  productName: '商品名称',
  productCode: '商品编号',
  spec: '规格型号',
  attr: '辅助属性',
  unit: '单位',
  warehouse: '仓库',
  price: '单价',
  effectiveDiscount: '折扣(%)',
  batch: '批次',
  mfd: '生产日期',
  serialText: '序列号',
  quantity: '数量',
  amount: '金额',
  taxRate: '税率(%)',
  taxAmount: '税额',
  total: '价税合计',
  remark: '备注信息'
}
const checkedColumns = ref<string[]>(Object.keys(columnLabels).filter(key => !['batch', 'mfd', 'serialText'].includes(key)))
const visibleColumns = reactive<Record<string, boolean>>({})
watch(
  checkedColumns,
  (val) => {
    for (const k in columnLabels) visibleColumns[k] = val.includes(k)
  },
  { immediate: true }
)


// 批量设置税率
const showTaxBatch = ref(false)
const batchTax = ref<number | null>(null)
function applyTaxBatch() {
  if (readOnly.value || batchTax.value == null) return
  tableData.value.forEach((r: any) => {
    if (r.productName) r.taxRate = Number(batchTax.value)
    recalculate(r)
  })
  showTaxBatch.value = false
  ElMessage.success('批量设置税率完成')
}

// 金额/税额/合计计算
function recalculate(row: any) { recalculatePurchaseRow(row) }

// === 状态栏更新 ===
function updateStatusBar() {
  // 重新计算总条数和总合计（通过 computed 自动更新）
  const validRows = tableData.value.filter((r) => r.productName)
  const totalCount = validRows.length
  const totalSum = validRows.reduce((sum, r) => sum + (Number(r.total) || 0), 0)

  console.log(`状态栏已更新：总条数=${totalCount}，总合计=${totalSum.toFixed(2)}`)
}

// 仓库选择
function handleWarehouseConfirm(selected: any) {
  if (!selected || currentWarehouseIndex.value === null) return
  const row = tableData.value[currentWarehouseIndex.value]
  if (readOnly.value) return
  row.warehouse = String(selected.id || selected.warehouseId || selected.key || '')
  row.warehouseName = selected.name || selected.warehouseName || ''
  rowPopoverVisible.value[currentWarehouseIndex.value] = false
  ElMessage.success(`已选择仓库：${row.warehouseName || row.warehouse}`)
}

function handleBatchWarehouseSelect(selected: any) {
  if (!selected || readOnly.value) return
  const selectedName = selected.name || selected.warehouseName || ''
  tableData.value.forEach((r) => {
    if (r.productName && !readOnly.value) { r.warehouse = String(selected.id || selected.warehouseId || selected.key || ''); r.warehouseName = selectedName }
  })
  batchWarehouseVisible.value = false
  ElMessage.success(`已批量设置仓库：${selectedName}`)
}

// 商品选择
const showProductPopup = ref(false)
const currentRowIndex = ref<number | null>(null)

function openProductPopup(index: number) {
  if (readOnly.value) return
  currentRowIndex.value = index
  showProductPopup.value = true
}

function handleTableProductConfirm(selected: any[]) {
  if (readOnly.value || !selected?.length || currentRowIndex.value === null) return
  const inserted = selected.map(first => ({
    productName: first.name || '', productCode: first.number || first.code || '', goodsId: String(first.id || first.key || first.goodsId || ''),
    spec: first.spec || first.model || '', attr: first.selectedAttr || first.attr || '', unit: first.unit || '',
    warehouse: '', warehouseName: '', price: first.buy ?? first.purchasePrice ?? 0, quantity: 1,
    discount: 0, effectiveDiscount: 0, taxRate: 0, amount: 0, taxAmount: 0, total: 0, remark: ''
  }))
  inserted.forEach(recalculate)
  tableData.value.splice(currentRowIndex.value, 1, ...inserted)
  if (tableData.value.at(-1)?.productName) tableData.value.push({ productName: '', goodsId: '', warehouse: '', price: '', quantity: '', taxRate: '' })
  rowPopoverVisible.value = tableData.value.map(() => false)
  showProductPopup.value = false
}

// 删除行
function deleteRow(index: number) {
  if (readOnly.value) return
  tableData.value.splice(index, 1)
  if (!tableData.value.length || tableData.value[tableData.value.length - 1]?.productName) tableData.value.push({ productName: '', goodsId: '', warehouse: '', price: '', quantity: '', taxRate: '' })
  rowPopoverVisible.value.splice(index, 1)
  ElMessage.success('已删除该行')
}

// 可编辑单元格
type EditableField = 'price' | 'quantity' | 'taxRate' | 'effectiveDiscount' | 'remark'

function getCaretPosition(el: HTMLElement): number {
  const sel = window.getSelection()
  if (!sel || sel.rangeCount === 0) return 0
  const range = sel.getRangeAt(0)
  const preRange = range.cloneRange()
  preRange.selectNodeContents(el)
  preRange.setEnd(range.endContainer, range.endOffset)
  return preRange.toString().length
}

function setCaretPosition(el: HTMLElement, pos: number) {
  const selection = window.getSelection()
  if (!selection) return
  const range = document.createRange()
  if (!el.firstChild) el.appendChild(document.createTextNode(''))
  const node = el.firstChild as Text
  const len = node.length
  const offset = Math.max(0, Math.min(pos, len))
  range.setStart(node, offset)
  range.collapse(true)
  selection.removeAllRanges()
  selection.addRange(range)
}

function onEditableInput(row: any, field: EditableField, e: Event) {
  const el = e.target as HTMLElement | null
  if (!el) return

  const caret = getCaretPosition(el)
  const raw = el.innerText ?? ''

  if (field === 'remark') {
    row.remark = raw
    return
  }

  const cleaned = raw.replace(/[^\d.]/g, '')
  row[field] = cleaned
  recalculate(row)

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
  row[field] = Number.isFinite(num) ? String(num) : ''
  recalculate(row)
}

// 总条数和总合计
const totalCount = computed(
  () => tableData.value.filter((r: any) => r.productName && r.quantity > 0).length
)

const totalSum = computed(() => {
  const sum = tableData.value
    .filter((r) => r.productName)
    .reduce((acc, r) => acc + (Number(r.total) || 0), 0)
  return sum.toFixed(4)
})

// 底部表单字段
const purchaseBookFields = [
  'documentCost', // 单据金额
  'actualAmount', // 实际金额
  'paidAmount', //实付金额
  'documentFee', // 单据费用
  'settlementAccount', // 结算账户
  'relatedPerson', // 关联人员
  'logistics', // 物流信息
  'remarks' // 备注信息
]

/* 底部表单数据 */
const footer = reactive({
  documentCost: '',
  actualAmount: '',
  receivedAmount: '',
  documentFee: '',
  settlementAccount: '',
  relatedPerson: '',
  logistics: '',
  documentAttachment: '',
  remarks: ''
})

/* 保存 */
const documentNetAmount = computed(() => tableData.value.filter(row => row.productName).reduce((sum, row) => sum + (Number(row.amount) || 0), 0))
watch(totalSum, value => { if (documentFormRef.value?.formdata) documentFormRef.value.formdata.actualAmount = Number(value) })
async function loadDocument() {
  const sequence = ++documentSequence
  loading.value = true
  loadError.value = ''; saveError.value = ''; currentDocument.value = null
  savedSnapshot.value = null
  tableData.value = []
  try {
    if (!props.record?.id) throw new Error('请从已保存的采购单列表打开详情')
    const response = await PurchaseNoteAPI.getDocument(String(props.record.id))
    if (sequence !== documentSequence || !props.visible) return false
    if (response.code !== 10000 || !response.data) throw new Error(response.message || '采购单读取失败')
    if (String(response.data.header.id) !== String(props.record.id)) throw new Error('采购单编号不匹配，请返回重新选择')
    currentDocument.value = response.data
    const source = response.data.header
    supplierId.value = String(source.supplier || '')
    supplierName.value = source.supplierName || source.supplier || ''
    supplierModel.value = { id: supplierId.value, name: supplierName.value }
    header.documentDate = String(source.time_text || source.time || '').slice(0, 10)
    header.documentNumber = source.number || ''
    isApproved.value = Number(source.examine) === 1
    isChecked.value = Number(source.check) === 1
    tableData.value = purchaseEditorRows(response.data)
    if (!isApproved.value && !isChecked.value) {
      tableData.value.push({ productName: '', goodsId: '', warehouse: '', price: '', quantity: '', taxRate: '' })
    }
    rowPopoverVisible.value = tableData.value.map(() => false)
    await nextTick()
    let files: any[] = []
    if (source.file) {
      try { const parsed = JSON.parse(source.file); files = Array.isArray(parsed) ? parsed : [] }
      catch { files = String(source.file).split(',').filter(Boolean).map(url => ({ url, name: url.split('/').pop() })) }
    }
    let logistics: any = source.logistics || ''
    try { logistics = JSON.parse(logistics) } catch { /* Existing plain tracking number. */ }
    if (documentFormRef.value?.formdata) Object.assign(documentFormRef.value.formdata, {
      documentCost: Number(source.total || 0), actualAmount: Number(source.actual || 0), paidAmount: Number(source.money || 0), documentFee: Number(source.cost || 0),
      settlementAccount: source.account || '', settlementAccountName: source.accountName || '', relatedPerson: source.people || '', relatedPersonName: source.peopleName || '',
      logistics: typeof logistics === 'object' && logistics ? logistics : { key: 'auto', name: '自动识别', number: String(logistics || '') },
      documentAttachment: files.map(file => ({ ...file, status: 'success' })), remarks: source.data || ''
    })
    await nextTick()
    savedSnapshot.value = editableSnapshot()
    return true
  } catch (error) { if (sequence === documentSequence) loadError.value = extractErrorMessage(error); return false }
  finally { if (sequence === documentSequence) loading.value = false }
}
async function handleSave() {
  if (readOnly.value || !currentDocument.value || !documentFormRef.value) return
  saving.value = true; saveError.value = ''
  try {
    const payload = purchaseEditorPayload(currentDocument.value, header, supplierId.value, tableData.value, documentFormRef.value.formdata)
    const response = await PurchaseNoteAPI.revise(payload)
    if (response.code !== 10000) throw new Error(response.message || '采购单保存失败')
    if (!await loadDocument()) throw new Error('保存请求已提交，但读取结果失败，请重新加载单据核对')
    ElMessage.success('修改已保存，请核对采购单')
    emit('changed')
  } catch (error) { saveError.value = extractErrorMessage(error); ElMessage.error(saveError.value) }
  finally { saving.value = false }
}
watch(() => [props.visible, props.record?.id], () => {
  if (props.visible) void loadDocument()
  else { documentSequence++; loading.value = false }
}, { immediate: true })

/* 工具函数：数字加千分位 */
const formatNumber = (n: number | undefined | null) => {
  const num = Number(n ?? 0)
  return Number.isFinite(num) ? num.toLocaleString() : '0'
}
</script>

<style scoped>
:deep(.el-icon svg) {
  width: 16px;
  height: 16px;
  fill: currentColor; /* 继承字体颜色 */
}

/* 顶部工具栏固定 */
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 12px 0;
  flex-shrink: 0;
  border-bottom: 1px solid #ebeef5;
}
.toolbar .left {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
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

/* 主体部分（表格） */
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

.flex-center {
  display: flex;
  align-items: center;
  justify-content: center;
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

.status-item {
  margin-right: 20px;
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

/* 底部表单固定底部 */
.footer-form,
:deep(.document-form) {
  flex-shrink: 0;
  border-top: 1px solid #ebeef5;
  padding: 12px 16px;
  background: #f9fafb;
}

</style>



<style scoped>.party-selector.el-button{width:auto!important;min-width:100px;padding:8px 12px;gap:6px}</style>

<style scoped>
.toolbar{flex-wrap:wrap;gap:12px}.toolbar .left{display:flex;flex-wrap:wrap;gap:12px;align-items:center}.toolbar .right{display:flex;flex-wrap:wrap;gap:8px}.main,.table-wrap{min-width:0;max-width:100%}.editable-cell{min-height:24px}.editable-cell[contenteditable="true"]{background:#f3f8ff;border-bottom:1px dashed #a5bddc}
</style>

<style scoped>
.party-selector{max-width:100%}.party-selector span{max-width:220px;overflow:hidden;text-overflow:ellipsis}.toolbar .left,.toolbar .right{max-width:100%}
</style>
