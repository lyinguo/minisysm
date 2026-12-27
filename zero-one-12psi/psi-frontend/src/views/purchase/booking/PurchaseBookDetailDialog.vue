<template>
  <DocumentPanel v-if="innerVisible" v-show="!receiptId && !receiveVisible" class="pb-detail-dialog" title="采购订单详情"
    :back="backLabel || '返回采购订单列表'" :busy="saveBusy || auditBusy || attachmentBusy || submissionBusy"
    :dirty="hasUnsavedChanges" @close="innerVisible = false">
    <el-alert v-if="auditError" :title="auditError" type="error" :closable="false" show-icon />
    <TradeProgress v-if="stockState !== 3" :steps="['保存订单','提交审批','审核通过',stockState === 1 ? '继续收货' : '收货入库']"
      :done="isApproved ? stockState === 2 ? 4 : 3 : isSubmitted ? 2 : hasUnsavedChanges ? 0 : 1" />
    <div class="order-progress">
      <div class="order-summary" role="status">
        <strong class="number-input">{{ header.documentNumber }}</strong>
        <el-tag v-if="isApproved" class="approved-stamp" type="success">已审核</el-tag>
        <el-tag v-else-if="isSubmitted" type="warning">待审核</el-tag>
        <el-tag v-else type="info">{{ hasUnsavedChanges ? '修改未保存' : '草稿' }}</el-tag>
        <span>{{ totalCount }} 行商品 · 含税合计 {{ totalSum }} 元</span>
        <div v-if="isApproved && stockState !== 3 && receivedSummary" class="receiving-summary">{{ receivedSummary }}</div>
        <div class="next-step"><b>下一步</b>{{ nextStep }}</div>
      </div>
      <el-button v-if="isApproved" type="primary" :disabled="auditBusy" @click="handleGeneratePurchaseOrder">
        收货及入库进度
      </el-button>
      <el-button v-else-if="isSubmitted" type="primary" :loading="auditBusy"
        :disabled="hasUnsavedChanges || saveBusy || attachmentBusy" @click="toggleApprove">审核</el-button>
      <OrderSubmission
        v-else-if="stockState === 0"
        :key="String(orderId)"
        :id="String(orderId)"
        :number="header.documentNumber"
        :supplier="supplierModel.name"
        :version="documentVersion"
        :submitted="false"
        :disabled="hasUnsavedChanges || saveBusy || attachmentBusy || auditBusy"
        @busy="submissionBusy = $event"
        @changed="submittedOrder"
      />
    </div>
    <!-- 顶部工具栏 -->
    <div class="toolbar">
      <div class="left">
        <!-- 供应商 -->
        <div class="form-item">
          <label class="form-label">供应商</label>
          <el-input
            v-model="supplierModel.name"
            :disabled="readOnlyOrder"
            placeholder="请选择供应商"
            readonly
            clearable
            class="supplier-input"
            style="cursor: pointer"
            @focus="showSupplierDialog = true"
            @clear="handleClearSupplier"
          >
            <template #suffix>
              <el-icon v-if="!readOnlyOrder" @click.stop="showSupplierDialog = true" style="cursor: pointer">
                <ArrowDown />
              </el-icon>
            </template>
          </el-input>

          <!-- 供应商搜索对话框 -->
          <el-dialog
            v-model="showSupplierDialog"
            title="供应商搜索"
            width="720px"
            append-to-body
            :close-on-click-modal="false"
            :modal="true"
            destroy-on-close
          >
            <div @click.stop @mousedown.stop @mouseup.stop>
              <p>这里仅列出能供应本单全部商品的供货商。缺少关系时，请先在商品管理中关联。</p>
              <el-input v-model="supplierSearch" placeholder="按供应商名称或编号搜索" clearable />
              <el-alert v-if="supplierError" type="error" :title="supplierError" :closable="false" />
              <el-table v-loading="loadingSuppliers" :data="matchingSuppliers" max-height="300" empty-text="没有匹配的供货商">
                <el-table-column prop="name" label="供应商" />
                <el-table-column prop="number" label="编号" />
                <el-table-column label="操作" width="90">
                  <template #default="{row}"><el-button link type="primary" @click="handleSupplierSearch(row)">选用</el-button></template>
                </el-table-column>
              </el-table>
            </div>
            <template #footer>
              <div @click.stop @mousedown.stop @mouseup.stop>
                <el-button @click="showSupplierDialog = false">关闭</el-button>
              </div>
            </template>
          </el-dialog>
        </div>

        <!-- 单据日期 -->
        <div class="form-item">
          <label class="form-label">单据日期</label>
          <el-date-picker
            v-model="header.documentDate"
            :disabled="readOnlyOrder"
            type="date"
            placeholder="2025-10-26"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            class="date-input"
          />
        </div>

      </div>
    </div>

    <!-- 分割线 -->
    <div class="divider"></div>

    <div v-if="!readOnlyOrder" class="draft-warehouse">
      <el-popover v-model:visible="batchWarehouseVisible" placement="bottom-start" trigger="click" width="400">
        <Warehouse @confirm="handleBatchWarehouseSelect" />
        <template #reference>
          <el-button type="primary" plain :disabled="saveBusy || auditBusy">
            {{ defaultWarehouse ? '更换统一仓库' : '统一设置入库仓库' }}
          </el-button>
        </template>
      </el-popover>
      <strong v-if="defaultWarehouse">{{ defaultWarehouse.name }}</strong>
      <template v-if="defaultWarehouse && separateCount">
        {{ separateCount }} 行已单独选仓，更换统一仓库时保留。
        <el-button link type="primary" :disabled="saveBusy || auditBusy" @click="selectDefault(defaultWarehouse, true)">全部改用此仓</el-button>
      </template>
      <span v-else>{{ defaultWarehouse ? '新增商品沿用此仓，个别商品可单独改仓。' : '统一设置会替换全部商品的仓库，之后可单独改仓。' }}</span>
    </div>

    <!-- 主体内容 -->
    <div class="main">
      <!-- 表格部分 -->
      <div class="table-wrap">
        <el-table :data="displayRows" border highlight-current-row max-height="390" style="width: 100%">
          <!-- 第一列：设置按钮 + 序号 -->
          <el-table-column label="设置" width="70" align="center">
            <template #header>
              <el-button link aria-label="设置显示列" size="small" @click="showColumnSetting = true">
                <el-icon><Setting /></el-icon>
              </el-button>
            </template>
            <template #default="scope">
              {{ scope.$index + 1 }}
            </template>
          </el-table-column>

          <!-- 第二列：操作 -->
          <el-table-column v-if="!readOnlyOrder" label="操作" width="100" align="center">
            <template #default="scope">
              <el-button
                v-if="!scope.row.productName"
                :disabled="readOnlyOrder"
                link
                type="primary"
                aria-label="添加商品"
                size="small"
                @click="openProductPopup(scope.$index)"
              >
                <el-icon><Edit /></el-icon>
              </el-button>
              <el-button v-else link type="danger" aria-label="移除商品" size="small" @click="deleteRow(scope.$index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </template>
          </el-table-column>

          <!-- 商品名称（表头带常规/扫码开关） -->
          <el-table-column v-if="visibleColumns.productName" label="商品名称" min-width="210" align="center">
            <template #header>
              <div class="flex-center">
                <span>商品名称</span>
              </div>
            </template>
            <template #default="{ row }">{{ row.productName }}</template>
          </el-table-column>

          <el-table-column
            v-if="visibleColumns.productCode"
            prop="productCode"
            min-width="150"
            label="商品编号"
            align="center"
          />
          <el-table-column v-if="visibleColumns.spec" prop="spec" label="规格型号" min-width="120" align="center" />
          <el-table-column v-if="visibleColumns.attr" prop="attr" label="辅助属性" min-width="100" align="center" />
          <el-table-column v-if="visibleColumns.unit" prop="unit" label="单位" min-width="80" align="center" />

          <el-table-column v-if="visibleColumns.warehouse" label="入库仓库" min-width="190" align="center">
            <template #default="scope">
              <span v-if="readOnlyOrder">{{ scope.row.warehouse }}</span>
              <el-popover
                v-else-if="scope.row.productName"
                placement="bottom"
                trigger="click"
                width="400"
                v-model:visible="rowPopoverVisible[scope.$index]"
              >
                <Warehouse @confirm="handleWarehouseConfirm(scope.$index, $event)" />
                <template #reference>
                  <el-button :disabled="saveBusy || auditBusy" type="primary" link>
                    {{ scope.row.warehouse || '选择仓库' }}
                  </el-button>
                </template>
              </el-popover>
            </template>
          </el-table-column>

          <!-- 单价 -->
          <el-table-column label="单价" min-width="120" align="center">
            <template #default="{ row }">
              <div
                :contenteditable="!readOnlyOrder"
                class="editable-cell"
                @input="onEditableInput(row, 'price', $event)"
                @blur="onEditableBlur(row, 'price', $event)"
              >
                {{ row.price || '' }}
              </div>
            </template>
          </el-table-column>

          <!-- 数量 -->
          <el-table-column label="数量" min-width="110" align="center">
            <template #default="{ row }">
              <div
                :contenteditable="!readOnlyOrder"
                class="editable-cell"
                @input="onEditableInput(row, 'quantity', $event)"
                @blur="onEditableBlur(row, 'quantity', $event)"
              >
                {{ row.quantity || '' }}
              </div>
            </template>
          </el-table-column>

          <el-table-column label="减免(%)" align="center" width="110">
            <template #default="{ row }">
              <el-input v-if="row.productName" v-model="row.discount" aria-label="减免百分比" :disabled="readOnlyOrder" @change="recalculate(row)" />
            </template>
          </el-table-column>

          <el-table-column
            v-if="visibleColumns.amount"
            prop="warenumber"
            label="入库数量"
            align="center"
            width="100"
          />

          <el-table-column
            v-if="visibleColumns.amount"
            prop="amount"
            label="金额"
            align="center"
            width="100"
          />

          <!-- 税率(%) -->
          <el-table-column label="税率(%)" min-width="110" align="center">
            <!-- 表头：标题 + 批量按钮 -->
            <template #header>
              <div class="flex-center">
                <span>税率(%)</span>
                <el-button v-if="!readOnlyOrder" link aria-label="批量设置税率" size="small" @click="showTaxBatch = true">
                  <el-icon><Refresh /></el-icon>
                </el-button>
              </div>
            </template>

            <!-- 单行编辑 -->
            <template #default="{ row }">
              <div
                :contenteditable="!readOnlyOrder"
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
          <el-table-column label="备注信息" min-width="200" align="center">
            <template #default="{ row }">
              <div
                :contenteditable="!readOnlyOrder"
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

      </div>

      <div class="divider"></div>

      <!-- 底部表单 -->
      <DocumentForm ref="documentFormRef" expected-arrival :fields="purchaseBookFields" :optional-fields="['relatedPerson', 'logistics']" :computed-amounts="true" :disabled="readOnlyOrder" />
      <PurchaseOrderAttachments :key="String(orderId)" :order-id="String(orderId)" :version="documentVersion" :items="attachments" :disabled="readOnlyOrder || hasUnsavedChanges || saveBusy || auditBusy" :legacy="!!originalFile && originalFile !== '[]'" @updated="attachmentUpdated" @busy="attachmentBusy = $event" />
    </div>

    <template #actions>
      <el-button v-if="isApproved" link type="danger" class="reverse" :loading="auditBusy"
        @click="toggleApprove">反审核</el-button>
      <el-button v-else :type="hasUnsavedChanges ? 'primary' : 'default'" :loading="saveBusy"
        :disabled="readOnlyOrder || auditBusy || saveBusy || attachmentBusy" @click="save">保存</el-button>
    </template>
  </DocumentPanel>
  <PurchaseOrderDetailDialog v-if="innerVisible && receiptId" :key="receiptId"
    visible :record="{ id: receiptId }" back-label="返回采购订单"
    @changed="emit('audit')" @update:visible="returnToBooking" />
  <PurchaseReceiveDialog v-model:visible="receiveVisible" :order-id="String(orderId)" @created="handleReceived" @open-draft="openReceivingDraft" />
</template>

<script setup lang="ts">
import TradeProgress from '@/components/trade/TradeProgress.vue'
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { ArrowDown, Setting, Edit, Delete, Refresh } from '@element-plus/icons-vue'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { nextTick } from 'vue'
import DocumentForm from '@/components/documentform/DocumentForm.vue'
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { defineAsyncComponent } from 'vue'
import Warehouse from '@/components/goodSearchConpoent/Warehouse.vue'
import { useOrderWarehouse } from './useOrderWarehouse'
import type { PurchaseOrderDetailResponse, PurchaseOrderDetailItem, PurchaseOrderUpdateDTO } from '@/apis/purchase/PurchaseBooking/order'
import { PurchaseOrderAPI, type PurchaseOrderAttachment, type PurchaseOrderAttachmentResult } from '@/apis/purchase/PurchaseBooking/order'
import PurchaseOrderAttachments from './PurchaseOrderAttachments.vue'
import type { ComponentPublicInstance } from 'vue'
import { usePurchaseStore } from '@/stores/purchase'
import PurchaseReceiveDialog from './PurchaseReceiveDialog.vue'
import OrderSubmission from './OrderSubmission.vue'
import { receivingAmounts } from '@/utils/receivingAmounts'
import { onBeforeUnmount } from 'vue'

const PurchaseOrderDetailDialog = defineAsyncComponent(() =>
  import('../order/PurchaseOrderDetailDialog.vue').then(module => module.default)
)

/* props & emits */
interface Props {
  visible: boolean
  record?: any
  backLabel?: string
}
const props = defineProps<Props>()
const emit = defineEmits(['update:visible', 'save', 'audit'])


// 初始化 Pinia store
const purchaseStore = usePurchaseStore()

// DocumentForm 组件引用
const documentFormRef = ref<ComponentPublicInstance<{ formdata: any }> | null>(null)
const saveBusy = ref(false)
const originalFile = ref('')
const documentVersion = ref('')
const attachments = ref<PurchaseOrderAttachment[]>([])
const attachmentBusy = ref(false)
function attachmentUpdated(result:PurchaseOrderAttachmentResult) {
  documentVersion.value=result.version
  attachments.value=result.items
  emit('audit')
}
const savedSnapshot = ref<string | null>(null)

/* v-model:visible */
const innerVisible = computed({
  get: () => props.visible,
  set: (v) => emit('update:visible', v)
})

/* 供应商组件 */
const supplierModel = reactive({
  name: '',
  id: '' // 保存供应商ID
})
const header = reactive({
  documentDate: '',
  documentNumber: ''
})

// 保存订单ID（用于更新）
const orderId = ref<string | number>('')

// 供应商选择对话框
const showSupplierDialog = ref(false)
const loadingSuppliers = ref(false), supplierError=ref(''),supplierSearch=ref('')
const supplierList=ref<Array<{id:string;name:string;number:string}>>([])
const matchingSuppliers=computed(()=>supplierList.value.filter(row=>
  [row.name,row.number].some(value=>value?.toLowerCase().includes(supplierSearch.value.trim().toLowerCase()))))
watch(showSupplierDialog,async visible=>{
  if(!visible)return
  supplierList.value=[]
  supplierSearch.value=''
  supplierError.value=''
  loadingSuppliers.value=true
  try{
    const goods=tableData.value.filter(r=>r.productName).map(r=>String(r.goodsId || ''))
    const result=await PurchaseOrderAPI.eligibleSuppliers({order:String(orderId.value),goods})
    if(result.code!==10000 || !result.data)throw new Error(result.message || '查询可选供货商失败')
    supplierList.value=result.data
  }catch(error){
    supplierError.value=error instanceof Error ? error.message : '查询可选供货商失败'
  }finally{loadingSuppliers.value=false}
})

// 处理供应商搜索
function handleSupplierSearch(params: any) {
  if (params && typeof params === 'object') {
    const name = params.name || params.supplierName || ''
    const id = params.id || params.key || params.value || ''
    supplierModel.name = name || ''
    supplierModel.id = id || ''
  }
  showSupplierDialog.value = false
}

// 清除供应商
function handleClearSupplier() {
  supplierModel.name = ''
  supplierModel.id = ''
}

/* 底部表单 */
const footer = reactive({
  documentCost: '',
  actualAmount: '',
  relatedPerson: '',
  arrivalDate: '',
  logistics: '',
  remark: ''
})

// 定义表格行数据类型
interface TableRowData {
  discount?: string | number
  discountAmount?: string | number
  productName: string
  productCode: string
  goodsId?: string // 商品ID（用于更新接口）
  spec: string
  attr: string
  unit: string
  warehouse: string // 仓库名称（用于显示）
  warehouseId?: string // 仓库ID（用于更新接口）
  price: string | number
  quantity: string | number
  warenumber: string | number
  amount: string | number
  taxRate: string | number
  taxAmount: string | number
  total: string | number
  remark: string
}

// ① 先定义表格数据
const tableData = ref<TableRowData[]>([
  {
    productName: '',
    productCode: '',
    goodsId: '',
    spec: '',
    attr: '',
    unit: '',
    warehouse: '',
    warehouseId: '',
    price: '',
    quantity: '',
    warenumber: '',
    amount: '',
    taxRate: '',
    taxAmount: '',
    total: '',
    remark: ''
  }
])

// ② 然后根据表格的行数，初始化一模一样长度的弹层可见性数组
const rowPopoverVisible = ref<boolean[]>(tableData.value.map(() => false))

const { defaultWarehouse, separateCount, restoreWarehouse, selectDefault, selectLine } =
  useOrderWarehouse(() => tableData.value.filter(row => !!row.productName))
const batchWarehouseVisible = ref(false)

// 商品弹窗控制
const showProductPopup = ref(false)
const currentRowIndex = ref<number | null>(null)


function handleWarehouseConfirm(index: number, selected: { id: string; name: string }) {
  const row = tableData.value[index]
  if (!row?.productName || readOnlyOrder.value || saveBusy.value || auditBusy.value) return
  selectLine(row, selected)
  rowPopoverVisible.value[index] = false
}

function handleBatchWarehouseSelect(selected: { id: string; name: string }) {
  if (readOnlyOrder.value || saveBusy.value || auditBusy.value) return
  selectDefault(selected)
  batchWarehouseVisible.value = false
}

/* 审核状态 */
function editableSnapshot() {
  const f = documentFormRef.value?.formdata
  return JSON.stringify({header, supplier:supplierModel.id, rows:tableData.value.filter(r=>r.productName || r.goodsId).map(r=>({goods:r.goodsId,warehouse:r.warehouseId,attr:r.attr,unit:r.unit,price:Number(r.price),quantity:Number(r.quantity),discount:Number(r.discount || 0),amount:Number(r.amount),discountAmount:Number(r.discountAmount || 0),taxRate:Number(r.taxRate),taxAmount:Number(r.taxAmount),total:Number(r.total),remark:r.remark})),people:f?.relatedPerson || '',arrival:f?.arrivalDate || '',logistics:typeof f?.logistics==='object'?f.logistics?.number || '':f?.logistics || '',remark:f?.remarks || ''})
}
const hasUnsavedChanges = computed(() => savedSnapshot.value !== null && editableSnapshot() !== savedSnapshot.value)
const isApproved = ref(false)
const isSubmitted = ref(false)
const submissionBusy = ref(false)
const readOnlyOrder = computed(() => isApproved.value || isSubmitted.value || submissionBusy.value)
const displayRows = computed(() => readOnlyOrder.value
  ? tableData.value.filter(row => row.goodsId || row.productName)
  : tableData.value)
const stockState = ref(0)
const lastReceipt = ref<Array<{quantity: number; warenumber: number; unit: string}> | null>()
let receiptRequest = 0
async function returnToBooking() {
  receiptId.value = ''
  const request = ++receiptRequest
  const id = String(orderId.value)
  lastReceipt.value = null
  try {
    const response = await PurchaseOrderAPI.receivePreview(id)
    if (request !== receiptRequest || !innerVisible.value || String(orderId.value) !== id) return
    if (response.code !== 10000 || !response.data?.items) throw new Error()
    const {header, items} = response.data
    stockState.value = Number(header.state)
    lastReceipt.value = items.map(line => ({
      unit: String(line.unit || ''), quantity: Number(line.nums), warenumber: Number(line.handle || 0)
    }))
  } catch {
    if (request === receiptRequest) ElMessage.warning('未能刷新入库进度，请重新打开订单核对')
  }
}
const receivedSummary = computed(() => {
  if (lastReceipt.value === null) return '正在核对收货记录，如未更新请重新打开订单'
  const groups = new Map<string, {ordered:number; received:number}>()
  const lines = lastReceipt.value ?? tableData.value.filter(line => line.productName || line.goodsId)
  for (const line of lines) {
    const unit = String(line.unit || '')
    const group = groups.get(unit) || { ordered: 0, received: 0 }
    group.ordered += Math.round(Number(line.quantity) * 10000)
    group.received += Math.round(Number(line.warenumber || 0) * 10000)
    if (!Number.isFinite(group.ordered + group.received) || group.received > group.ordered || group.received < 0)
      return '请核对收货数量'
    groups.set(unit, group)
  }
  return Array.from(groups, ([unit,g]) =>
    '订购 ' + g.ordered/10000 + unit + ' · 已入库 ' + g.received/10000 + unit +
    ' · 未入库 ' + (g.ordered-g.received)/10000 + unit).join(' ｜ ')
})
const nextStep = computed(() => {
  if (hasUnsavedChanges.value) return '请先保存修改，再从采购订单列表提交审批。'
  if (!isApproved.value) {
    if (isSubmitted.value) return '等待审核人核对并审核。审核订单不会入库或付款。'
    if (stockState.value !== 0) return '当前订单不能送审，请返回列表核对入库状态。'
    return '核对供应商、商品和金额后提交审批。'
  }
  if (stockState.value === 3) return '订单已关闭，可查看入库记录。'
  if (stockState.value === 2) return '已全部入库，可查看关联采购单。'
  if (stockState.value === 1) return '已部分入库。剩余商品到货后，可继续收货或查看已有采购单。'
  return '到货后点“收货及入库进度”，按实收数量开采购单，审核采购单后入库。'
})
const auditBusy = ref(false)
const auditError = ref('')
function submittedOrder(result: { submitted: boolean; version: string }) {
  if (!result.submitted || !/^[0-9a-f]{64}$/.test(result.version)) {
    auditError.value = '提交状态未确认，请重新打开订单核对。'
    return
  }
  auditError.value = ''
  documentVersion.value = result.version
  isSubmitted.value = true
  emit('audit')
}
const toggleApprove = async () => {
  if (auditBusy.value || saveBusy.value || attachmentBusy.value || submissionBusy.value) return
  if (!isApproved.value && !isSubmitted.value) return
  auditError.value = ''
  if (hasUnsavedChanges.value) { auditError.value = '请先保存修改，再重新打开订单核对审核'; return }
  if (!orderId.value) { auditError.value = '请先保存并重新打开实际订单'; return }
  if (!/^[0-9a-f]{64}$/.test(documentVersion.value)) { auditError.value = '请重新打开详情取得当前订单版本'; return }
  const targetId = orderId.value
  const version = documentVersion.value
  const reversing = isApproved.value
  auditBusy.value = true
  try {
    if (reversing) {
      await ElMessageBox.confirm(
        '确认撤销采购订单 ' + header.documentNumber + ' 的审核？重新审核前不能继续收货。',
        '反审核采购订单',
        { type: 'warning', confirmButtonText: '确认反审核', cancelButtonText: '取消' }
      )
      if (!innerVisible.value || orderId.value !== targetId || documentVersion.value !== version) return
    }
    const result = await PurchaseOrderAPI.auditPurchaseOrders([String(targetId)], reversing ? 0 : 1, version)
    if (orderId.value !== targetId) return
    if (result.code !== 10000) throw new Error(result.message || '审核操作失败')
    const actual = await PurchaseOrderAPI.orderStatus(targetId)
    if (orderId.value !== targetId) return
    if (actual.code !== 10000 || !actual.data) throw new Error(actual.message || '状态读取失败，请关闭详情重新查询')
    isSubmitted.value = !!actual.data.submitted
    isApproved.value = Number(actual.data.examine) === 1
    stockState.value = Number(actual.data.state ?? 0)
    documentVersion.value = actual.data.version || ''
    if (!/^[0-9a-f]{64}$/.test(documentVersion.value)) throw new Error('已提交操作，但当前版本读取失败，请关闭详情重新核对')
    emit('audit')
    ElMessage.success(isApproved.value ? '采购订单已审核' : '采购订单已反审核')
  } catch (error) {
    if (error === 'cancel' || error === 'close' || orderId.value !== targetId) return
    auditError.value = error instanceof Error ? error.message : '审核操作失败'
  }
  finally { auditBusy.value = false }
}

/**
 * 将接口返回的商品数据转换为表格数据格式
 */
function convertDetailItemToTableRow(item: PurchaseOrderDetailItem): TableRowData {
  return {
    discount: item.discount ?? 0,
    discountAmount: item.dsc ?? 0,
    productName: item.name || '',
    productCode: item.number || item.goods || '',
    goodsId: item.goods || '', // 保存商品ID（用于更新）
    spec: item.spec || '',
    attr: item.attr || '',
    unit: item.unit || '',
    warehouse: item.warehouseName || item.warehouse || '',
    warehouseId: item.warehouse || '', // 保存仓库ID（用于更新）
    price: item.price ? String(item.price) : '',
    quantity: item.nums ? String(item.nums) : '',
    warenumber: item.handle ? String(item.handle) : '',
    amount: item.amount ? Number(item.amount) : 0,
    taxRate: item.tax ? String(item.tax) : '',
    taxAmount: item.tat ? Number(item.tat) : 0,
    total: item.tpt ? Number(item.tpt) : 0,
    remark: item.data || ''
  }
}

/**
 * 填充详情数据到表单和表格
 */
function fillDetailData(detailData: PurchaseOrderDetailResponse) {
  savedSnapshot.value = null
  if (!detailData) return

  // 将详情数据转换为数组（处理单个对象或数组的情况）
  const items: PurchaseOrderDetailItem[] = Array.isArray(detailData) ? detailData : [detailData]

  if (items.length === 0) return

  // 获取第一个商品的其他详情信息（所有商品共享同一份订单信息）
  const firstItem = items[0]
  const otherDetail = firstItem.purchaseOrderOtherDetailDTO

  // 填充头部信息
  if (otherDetail) {
    header.documentDate = otherDetail.time || ''
    header.documentNumber = otherDetail.number || ''
    supplierModel.name = otherDetail.supplierName || (otherDetail.supplier ? '供应商资料缺失，请重新选择' : '')
    supplierModel.id = otherDetail.supplier || ''
    originalFile.value = otherDetail.file ?? ''
    documentVersion.value = otherDetail.version || ''
    attachments.value = otherDetail.attachments || []
    
    // 填充底部表单数据到 footer（用于保存时使用）
    footer.actualAmount = otherDetail.actual ? String(otherDetail.actual) : ''
    footer.arrivalDate = otherDetail.arrivalTime || ''
    footer.logistics = otherDetail.logistics || ''
    footer.remark = otherDetail.data || ''
    footer.documentCost = otherDetail.total ? String(otherDetail.total) : ''
    footer.relatedPerson = otherDetail.people || ''
    
    // 填充底部表单（DocumentForm 组件）
    nextTick(() => {
      if (documentFormRef.value?.formdata) {
        const formdata = documentFormRef.value.formdata
        if (otherDetail.actual !== undefined && otherDetail.actual !== null) {
          formdata.actualAmount = Number(otherDetail.actual)
        }
        if (otherDetail.arrivalTime) {
          formdata.arrivalDate = otherDetail.arrivalTime
        }
        formdata.logistics = { key: 'auto', name: '自动识别', number: otherDetail.logistics || '' }
        formdata.remarks = otherDetail.data || ''
        if (otherDetail.total !== undefined && otherDetail.total !== null) {
          formdata.documentCost = Number(otherDetail.total)
          formdata.documentBaseCost = Number(otherDetail.total)
        }
        formdata.relatedPerson = otherDetail.people || ''
        formdata.relatedPersonName = otherDetail.peopleName || (otherDetail.people ? '人员资料缺失，请重新选择' : '')
      }
      nextTick(() => { savedSnapshot.value = editableSnapshot() })
    })
  }

  // 填充表格数据
  const rows = items.map(convertDetailItemToTableRow)
  
  // 确保最后一行始终为空行（用于添加新商品）
  tableData.value = [...rows, {
    productName: '',
    productCode: '',
    goodsId: '',
    spec: '',
    attr: '',
    unit: '',
    warehouse: '',
    warehouseId: '',
    price: '',
    quantity: '',
    warenumber: '',
    amount: '',
    taxRate: '',
    taxAmount: '',
    total: '',
    remark: ''
  }]

  restoreWarehouse()
  batchWarehouseVisible.value = false
  rowPopoverVisible.value = tableData.value.map(() => false)
}

// 监听 record 变化，当有详情数据时填充
watch(
  () => props.record,
  (newRecord) => {
    if (newRecord && newRecord.detailData) {
      auditError.value = ''
      submissionBusy.value = false
      // 保存订单ID
      if (newRecord.id) {
        orderId.value = newRecord.id
      }
      
      fillDetailData(newRecord.detailData)
      
      const actualItems = Array.isArray(newRecord.detailData) ? newRecord.detailData : [newRecord.detailData]
      stockState.value = Number(actualItems[0]?.purchaseOrderOtherDetailDTO?.state ?? 0)
      isSubmitted.value = !!actualItems[0]?.purchaseOrderOtherDetailDTO?.submitted
      const actualStatus = actualItems[0]?.purchaseOrderOtherDetailDTO?.examine
      if (actualStatus !== undefined) {
        isApproved.value = Number(actualStatus) === 1
      } else {
        const status = String(newRecord.auditStatus)
        isApproved.value = status === '已审核' || status === '1' || status === 'true'
      }
    } else if (newRecord && !newRecord.detailData) {
      // 如果没有详情数据，重置表单（可能是新建）
      resetForm()
    }
  },
  { immediate: true, deep: true }
)

// 监听对话框显示状态，关闭时重置表单
let resetTimer: ReturnType<typeof setTimeout> | undefined
watch(
  () => props.visible,
  (visible) => {
    if (resetTimer) clearTimeout(resetTimer)
    if (!visible) {
      // 对话框关闭时，延迟重置表单（避免关闭动画时数据闪烁）
      resetTimer = setTimeout(() => {
        if (!props.visible) resetForm()
      }, 300)
    }
  }
)
onBeforeUnmount(() => { if (resetTimer) clearTimeout(resetTimer) })

/**
 * 重置表单数据
 */
function resetForm() {
  defaultWarehouse.value = undefined
  batchWarehouseVisible.value = false
  savedSnapshot.value = null
  documentVersion.value = ''
  attachments.value = []
  attachmentBusy.value = false
  originalFile.value = ''
  supplierModel.name = ''
  supplierModel.id = ''
  header.documentDate = ''
  header.documentNumber = ''
  footer.documentCost = ''
  footer.actualAmount = ''
  footer.relatedPerson = ''
  footer.arrivalDate = ''
  footer.logistics = ''
  footer.remark = ''
  isSubmitted.value = false
  submissionBusy.value = false
  isApproved.value = false
  stockState.value = 0
  orderId.value = ''
  
  // 重置表格数据为初始状态（一行空行）
  tableData.value = [{
    productName: '',
    productCode: '',
    goodsId: '',
    spec: '',
    attr: '',
    unit: '',
    warehouse: '',
    warehouseId: '',
    price: '',
    quantity: '',
    warenumber: '',
    amount: '',
    taxRate: '',
    taxAmount: '',
    total: '',
    remark: ''
  }]
  
  rowPopoverVisible.value = [false]
}


/**
 * 生成采购单处理函数（调用接口获取数据）
 */
async function handleGeneratePurchaseOrder() {
  if (!orderId.value) { ElMessage.warning('请先保存并重新打开实际订单'); return }
  if (!isApproved.value) { ElMessage.warning('请先审核采购订单，再生成收货草稿'); return }
  receiveVisible.value = true
}
const receiveVisible = ref(false)
const receiptId = ref('')
function openReceivingDraft(_number: string, id: string) {
  if (!innerVisible.value || !receiveVisible.value || !id) return
  receiveVisible.value = false
  receiptId.value = id
}
function handleReceived(document: {id:string;number:string}) {
  ElMessage.success('采购草稿已生成，尚未入库或付款')
  openReceivingDraft(document.number, document.id)
}
watch([innerVisible, orderId], () => {
  ++receiptRequest
  lastReceipt.value = undefined
  receiptId.value = ''
  receiveVisible.value = false
})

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

function onEditableInput(row: TableRowData, field: EditableField, e: Event) {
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

function onEditableBlur(row: TableRowData, field: EditableField, e: Event) {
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

// 从后端加载仓库列表

// 页面加载时获取仓库数据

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
  warenumber: '入库数量',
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

// ====== 常规/扫码 开关（放在"商品名称"表头）======
const scanMode = ref(false)

// ====== 批量设置：税率 ======
const showTaxBatch = ref(false)
const batchTax = ref<number | null>(null)
function applyTaxBatch() {
  if (batchTax.value == null) return
  tableData.value.forEach((r) => {
    if (r.productName) r.taxRate = Number(batchTax.value)
    recalculate(r)
  })
  showTaxBatch.value = false
  ElMessage.success('批量设置税率完成')
}

// ====== 金额/税额/合计 计算 ======
function recalculate(row: TableRowData) {
  const price = parseFloat(String(row.price)) || 0
  const qty = parseFloat(String(row.quantity)) || 0
  const rate = parseFloat(String(row.taxRate)) || 0

  try {
    const amount = receivingAmounts(price, qty, Number(row.discount || 0), rate)
    const gross = receivingAmounts(price, qty, 0, 0).net
    row.discountAmount = Number((gross - amount.net).toFixed(4))
    row.amount = amount.net
    row.taxAmount = Number((amount.actual - amount.net).toFixed(4))
    row.total = amount.actual
  } catch {
    row.amount = row.taxAmount = row.total = ''
  }

  // 计算完后立即刷新状态栏
  updateStatusBar()
}

// === 状态栏更新 ===
function updateStatusBar() {
  // 重新计算总条数和总合计
  const validRows = tableData.value.filter((r) => r.productName)
  const totalCount = validRows.length
  const totalSum = validRows.reduce((sum, r) => sum + (Number(r.total) || 0), 0)

  const formdata = documentFormRef.value?.formdata
  if (formdata) {
    formdata.documentCost = Number(validRows.reduce((sum, r) => sum + Number(r.amount || 0), 0).toFixed(4))
    formdata.actualAmount = Number(totalSum.toFixed(4))
  }
}

// ====== OperationPopTable -> 表格 的回填（不影响你 ag-grid 的 handleProductConfirm）======
function handleTableProductConfirm(selected: any[]) {
  if (!selected || selected.length === 0 || currentRowIndex.value === null) {
    showProductPopup.value = false
    return
  }
  const first = selected[0]
  const row = tableData.value[currentRowIndex.value]

  // 适配你的商品结构字段名（如有不同自己改一下）
  row.productName = first.name
  row.productCode = first.code || ''
  row.goodsId = first.id || first.key || first.value || first.code || '' // 保存商品ID
  row.spec = first.model || ''
  row.attr = first.category || ''
  row.unit = first.unit || ''
  if (!row.warehouseId && defaultWarehouse.value) selectLine(row, defaultWarehouse.value)
  row.price = first.purchasePrice ?? 0
  row.quantity = first.quantity ?? 1
  row.taxRate = row.taxRate ?? 13

  recalculate(row)
  showProductPopup.value = false

  // 保证最后一行始终为空行
  const last = tableData.value[tableData.value.length - 1]
  if (last && last.productName) {
    tableData.value.push({
      productName: '',
      productCode: '',
      goodsId: '',
      spec: '',
      attr: '',
      unit: '',
      warehouse: '',
      warehouseId: '',
      price: '',
      quantity: '',
      warenumber: '',
      amount: '',
      taxRate: '',
      taxAmount: '',
      total: '',
      remark: ''
    })
    // 👇 新增的这一行，也要有一个对应的"弹层是否显示"的位置
    rowPopoverVisible.value.push(false)
  }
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
  updateStatusBar()

  ElMessage.success('已删除该行')
}

const purchaseBookFields = [
  'documentCost', // 单据金额
  'actualAmount', // 实际金额
  'relatedPerson', // 关联人员
  'arrivalDate', // 预计到货日期
  'logistics', // 物流信息
  'remarks' // 备注信息
]

// 总条数和总合计（状态栏数据）
const totalCount = computed(
  () => tableData.value.filter((r) => r.productName && Number(r.quantity) > 0).length
)

const totalSum = computed(() => {
  const sum = tableData.value
    // 只统计有商品的行
    .filter((r) => r.productName)
    // 累加每一行的价税合计
    .reduce((acc, r) => acc + (Number(r.total) || 0), 0)

  return sum.toFixed(4)
})

/**
 * 将表格行数据转换为接口格式
 */
function convertTableRowToOrderInfo(row: TableRowData): any {
  return {
    goods: row.goodsId || row.productCode || '', // 商品ID
    warehouse: row.warehouseId || '',
    unit: row.unit || '',
    nums: parseFloat(String(row.quantity)) || 0,
    price: parseFloat(String(row.price)) || 0,
    total: parseFloat(String(row.amount)) || 0,
    tpt: parseFloat(String(row.total)) || 0,
    tax: parseFloat(String(row.taxRate)) || 0,
    tat: parseFloat(String(row.taxAmount)) || 0,
    attr: row.attr || '',
    data: row.remark || '',
    discount: Number(row.discount || 0),
    dsc: Number(row.discountAmount || 0)
  }
}

/* 保存 */
const save = async () => {
  if (saveBusy.value || readOnlyOrder.value || auditBusy.value || attachmentBusy.value) return
  auditError.value = ''
  try {
    // 验证必填字段
    if (!header.documentNumber) {
      ElMessage.error('单据编号不能为空')
      return
    }
    if (!supplierModel.id) {
      ElMessage.error('供应商不能为空')
      return
    }
    if (!header.documentDate) {
      ElMessage.error('单据日期不能为空')
      return
    }

    // 获取底部表单数据
    const formdata = documentFormRef.value?.formdata
    if (!formdata) {
      ElMessage.error('表单数据获取失败')
      return
    }

    // 验证实际金额
    if (formdata.actualAmount === undefined || formdata.actualAmount === null) {
      ElMessage.error('实际金额不能为空')
      return
    }

    // 验证预计到货日期
    if (!formdata.arrivalDate) {
      ElMessage.error('请选择预计到货日期')
      return
    }
    if (formdata.arrivalDate.slice(0, 10) < header.documentDate.slice(0, 10)) {
      ElMessage.error('预计到货日期不能早于单据日期')
      return
    }

    // 获取有效商品行（过滤掉空行）
    const validRows = tableData.value.filter((r) => r.productName && r.goodsId)
    
    if (validRows.length === 0) {
      ElMessage.error('请至少添加一条商品数据')
      return
    }

    // 验证每行的必填字段
    for (let i = 0; i < validRows.length; i++) {
      const row = validRows[i]
      if (!row.goodsId && !row.productCode) {
        ElMessage.error(`第 ${i + 1} 行的商品ID不能为空`)
        return
      }
      if (!row.warehouseId) {
        ElMessage.error(`第 ${i + 1} 行的仓库不能为空`)
        return
      }
      if (!row.unit) {
        ElMessage.error(`第 ${i + 1} 行的单位不能为空`)
        return
      }
    }

    // 计算单据金额（价税合计之和）
    const total = Number(validRows.reduce((sum, r) => sum + Number(r.amount || 0), 0).toFixed(4))
    const actual = Number(validRows.reduce((sum, r) => sum + Number(r.total || 0), 0).toFixed(4))

    // 构建更新数据
    const updateData: PurchaseOrderUpdateDTO = {
      version: documentVersion.value,
      id: orderId.value ? String(orderId.value) : undefined,
      number: header.documentNumber,
      supplier: supplierModel.id,
      time: header.documentDate,
      arrival: formdata.arrivalDate,
      actual,
      total: total,
      people: formdata.relatedPerson,
      data: formdata.remarks || '',
      logistics: typeof formdata.logistics === 'object' 
        ? formdata.logistics?.number || ''
        : formdata.logistics || '',
      file: originalFile.value,
      purchaseOrderInfoDTOList: validRows.map(convertTableRowToOrderInfo)
    }

    // 调用更新接口
    saveBusy.value = true
    const response = await PurchaseOrderAPI.updatePurchaseOrder(updateData)
    
    if (response.code === 10000) {
      ElMessage.success('订单已保存，可在采购订单列表提交审批')
      // 触发保存事件，让父组件刷新列表
      emit('save', {
        header,
        supplier: { name: supplierModel.name, id: supplierModel.id },
        tableData: tableData.value,
        footer,
        isApproved: isApproved.value
      })
      // 关闭对话框
      innerVisible.value = false
    } else {
      auditError.value = response.message || '订单修改失败'
      ElMessage.error(response.message || '订单修改失败')
    }
  } catch (error: any) {
    console.error('保存订单失败:', error)
    const errorMessage = error?.message || error?.response?.data?.message || '订单修改失败，请稍后重试'
    auditError.value = errorMessage
    ElMessage.error(errorMessage)
  } finally { saveBusy.value = false }
}
</script>

<style scoped>
:deep(.el-icon svg) {
  width: 16px;
  height: 16px;
  fill: currentColor; /* 继承字体颜色 */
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
.order-progress {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 10px;
  background: var(--el-color-primary-light-9);
}
.order-summary {
  flex: 1 1 450px;
  min-width: 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
  line-height: 1.6;
  color: var(--el-text-color-primary);
}
.number-input {
  font-size: 16px;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
  user-select: all;
}
.next-step {
  width: 100%;
  color: var(--el-text-color-regular);
  font-size: 13px;
}
.next-step b {
  color: var(--el-color-primary-dark-2);
  margin-right: 8px;
  font-weight: 600;
}
.order-progress .el-button {
  height: 38px;
  min-width: 110px;
}

/* 顶部工具栏固定 */
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  flex-shrink: 0;
}
.toolbar .left {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 10px 16px;
  min-width: 0;
  flex: 1;
}

/* 单个表单项 */
.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
}

/* 表单标签 */
.form-label {
  font-size: 13px;
  color: #606266;
  font-weight: 500;
  white-space: nowrap;
}

/* 供应商输入框 */
.supplier-input {
  width: 300px;
  max-width: 100%;
}

.supplier-input :deep(.el-input__inner) {
  cursor: pointer;
}

/* 单据日期 */
.date-input {
  width: 160px;
}

.toolbar :deep(.is-disabled .el-input__inner) {
  -webkit-text-fill-color: var(--el-text-color-primary);
}

/* 分割线 */
.divider {
  border-top: 1px solid #ebeef5;
}
.draft-warehouse {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  color: var(--el-text-color-regular);
  background: var(--el-color-primary-light-9);
  font-size: 13px;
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
  position: relative;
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

.reverse {
  margin-right: auto;
}

/* 生成弹窗样式 */
.generate-options {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 10px 0;
}

.generate-option-btn {
  width: 100%;
  height: 50px;
  font-size: 16px;
  font-weight: 500;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border: none;
  color: white;
  transition: all 0.3s ease;
  box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
}

.generate-option-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 20px rgba(102, 126, 234, 0.4);
  background: linear-gradient(135deg, #764ba2 0%, #667eea 100%);
}

.generate-option-btn:active {
  transform: translateY(0);
  box-shadow: 0 2px 10px rgba(102, 126, 234, 0.3);
}
</style>
