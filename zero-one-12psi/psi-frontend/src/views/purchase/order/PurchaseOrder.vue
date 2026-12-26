<template>
  <div class="page-container">
    <!-- 商品表格区域 -->
    <div class="table-section">
      <!-- 表单和按钮行 -->
      <div class="header-row">
        <!-- 左侧表单字段 -->
        <div class="header-form">
          <!-- 供应商 -->
          <div class="form-item">
            <label class="form-label">供应商</label>
            <el-select-v2 v-model="supplierId" filterable clearable placeholder="请选择本组织或公共供应商"
              class="supplier-input" style="width: 250px" :loading="supplierLoading"
              :options="supplierChoices" @change="handleSupplierSelectChange" @clear="handleClearSupplier" />
          </div>

          <!-- 单据日期 -->
          <div class="form-item">
            <label class="form-label">单据日期</label>
            <el-date-picker
              v-model="headerForm.documentDate"
              type="date"
              placeholder="选择单据日期"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
              class="date-input"
            />
          </div>

          <!-- 单据编号 -->
          <div class="form-item">
            <label class="form-label">单据编号</label>
            <el-input
              readonly :title="headerForm.documentNumber" :model-value="headerForm.documentNumber"
              placeholder="自动生成"
              class="number-input"
            />
          </div>
        </div>

      </div>

      <OrderItemsEmpty v-if="!hasProducts" :disabled="savingPurchase" @add="openProductPopup(0)" />
      <div v-else class="table-wrapper">
        <el-table :data="tableData" border highlight-current-row style="width: 100%">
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
          <el-table-column label="操作" width="100" align="center">
            <template #default="scope">
              <el-button v-if="!scope.row.productName" type="primary" link @click="openProductPopup(scope.$index)">
                添加商品
              </el-button>
              <el-button v-else type="danger" link @click="deleteRow(scope.$index)">移除</el-button>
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

          <!-- 仓库 -->
          <el-table-column v-if="visibleColumns.warehouse" label="仓库" align="center" min-width="180">
            <template #header>
              <div class="flex-center">
                <span>仓库</span>
                <el-select
                  v-model="batchWarehouseId"
                  filterable
                  clearable
                  size="small"
                  placeholder="批量设置"
                  style="width: 110px; margin-left: 6px"
                  @change="handleBatchWarehouseChange"
                >
                  <el-option
                    v-for="item in warehouseOptions"
                    :key="item.id"
                    :label="item.name"
                    :value="item.id"
                  />
                </el-select>
              </div>
            </template>
            <template #default="scope">
              <el-select
                v-model="scope.row.warehouseId"
                filterable
                clearable
                placeholder="选择仓库"
                style="width: 140px"
                @change="(val) => handleRowWarehouseChange(scope.row, val)"
              >
                <el-option
                  v-for="item in warehouseOptions"
                  :key="item.id"
                  :label="item.name"
                  :value="item.id"
                />
              </el-select>
            </template>
          </el-table-column>

          <!-- 单价 -->
          <el-table-column label="单价" align="center" min-width="120">
            <template #default="{ row }">
              <div
                contenteditable="true"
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
                contenteditable="true"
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
            <template #header>
              税率(%) <el-button type="primary" link @click="showTaxBatch = true">统一设置</el-button>
            </template>
            <template #default="{ row }">
              <div
                contenteditable="true"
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
                contenteditable="true"
                class="editable-cell"
                @input="onEditableInput(row, 'remark', $event)"
                @blur="onEditableBlur(row, 'remark', $event)"
              >
                {{ row.remark || '' }}
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>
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

    </div>

    <!-- 底部表单 -->
    <DocumentForm v-show="hasProducts" ref="documentFormRef" :fields="purchaseOrderFields" :amount="documentNetAmount" :amount-precision="4" :computed-amounts="true" :optional-fields="['relatedPerson', 'logistics', ...((Number(documentFormRef?.formdata.paidAmount) || 0) > 0 ? [] : ['settlementAccount'])]" />
    <footer v-if="hasProducts" class="entry-next">
      <div>
        <strong>{{ totalCount }} 行商品 · 价税合计 {{ totalSum }} 元</strong>
        <span role="status">{{ nextStep }}</span>
      </div>
      <el-button type="primary" :loading="savingPurchase" :disabled="!!missingStep || savingPurchase" @click="handleSave">
        保存草稿并去核对
      </el-button>
    </footer>

    <!-- 商品选择弹窗（用于 el-table） -->
    <OperationPopTable
      v-if="showProductPopup"
      @confirm="handleTableProductConfirm"
      @close="showProductPopup = false"
    />

  </div>
</template>

<script setup lang="ts">
import { usePageRevisit } from '@/composables/usePageRevisit'
import { tradeDocumentDefaults } from '@/utils/tradeDocumentDefaults'
import { purchaseSelectionRows, purchaseEntryPayload } from '@/utils/purchaseEntry'
import DocumentForm from '@/components/documentform/DocumentForm.vue'
import OrderItemsEmpty from '@/components/workspace/OrderItemsEmpty.vue'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import { ref, reactive, computed, onMounted, onBeforeUnmount, getCurrentInstance, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { AgGridVue } from 'ag-grid-vue3'
import { ModuleRegistry, AllCommunityModule } from 'ag-grid-community'
import 'ag-grid-community/styles/ag-grid.css'
import 'ag-grid-community/styles/ag-theme-alpine.css'
import type { GridReadyEvent, GridApi, ColDef, GridOptions } from 'ag-grid-community'
import { Setting } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { usePurchaseStore } from '@/stores/purchase'
import { PurchaseNoteAPI } from '@/apis/purchase/purchaseOrder'
import type { PurchaseNoteAddDTO } from '@/apis/purchase/purchaseOrder/type'

import axios from 'axios'

// 导入自定义 AG-Grid 组件
import Dispose from '@/components/ag-Grid/Dispose.vue'
import Scheme from '@/components/ag-Grid/Scheme.vue'
import Storeroom from '@/components/ag-Grid/Storeroom.vue'
import Allowance from '@/components/ag-Grid/Allowance.vue'
import TaxRate from '@/components/ag-Grid/TaxRate.vue'
import Setter from '@/components/ag-Grid/Setter.vue'
import OperationButton from '@/components/ag-Grid/OperationButton.vue'
// @ts-ignore
import QuickInput from '@/components/ag-Grid/QuickInput.vue'
import Company from '@/components/ag-Grid/Company.vue'
import Depot from '@/components/ag-Grid/Depot.vue'
import Storehouse from '@/components/ag-Grid/Storehouse.vue'
import Price from '@/components/ag-Grid/Price.vue'

import { nextTick } from 'vue'
import { ArrowDown } from '@element-plus/icons-vue'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'
import { CommonAPI } from '@/apis/common/api'

const supplierOptions = ref<Array<{ id: string; name: string; code: string }>>([])
const supplierLoading = ref(false)
const supplierChoices = computed(() => supplierOptions.value.map(item => ({
  value:item.id, label:item.code ? `${item.name} (${item.code})` : item.name
})))
const warehouseOptions = ref<Array<{ id: string; name: string }>>([])
const batchWarehouseId = ref<string | null>(null)
const supplierId = ref<string | null>(null)

async function loadSupplierOptions() {
  supplierLoading.value = true
  try {
    const result = await PurchaseOrderAPI.eligibleSuppliers()
    if (result.code !== 10000 || !Array.isArray(result.data)) throw new Error(result.message || '加载供应商失败')
    const rows = result.data
    supplierOptions.value = rows
      .map((row: any) => ({
        id: String(row.id ?? ''),
        name: row.name || '',
        code: row.number || row.code || ''
      }))
      .filter((item) => item.id)
  } catch (error) {
    console.error('加载供应商失败:', error)
    supplierOptions.value = []
    ElMessage.error(error instanceof Error ? error.message : '加载供应商失败')
  } finally {
    supplierLoading.value = false
  }
}

async function loadWarehouseOptions() {
  try {
    const list = await CommonAPI.getWarehouseNameList('note')
    warehouseOptions.value = (list || []).filter((item) => item.id && item.name)
  } catch (error) {
    console.error('加载仓库失败:', error)
    warehouseOptions.value = []
    ElMessage.error(error instanceof Error ? error.message : '加载仓库失败')
  }
}

function handleSupplierSelectChange(id: string | null) {
  const found = supplierOptions.value.find((item) => item.id === id)
  headerForm.supplier = found?.name || ''
  supplierId.value = id || null
  persistDraft()
}

function handleClearSupplier() {
  headerForm.supplier = ''
  supplierId.value = null
  persistDraft()
}

function handleRowWarehouseChange(row: any, warehouseId: string | null) {
  const found = warehouseOptions.value.find((item) => item.id === warehouseId)
  row.warehouseId = warehouseId || null
  row.warehouse = found?.name || ''
  persistDraft()
}

function handleBatchWarehouseChange(warehouseId: string | null) {
  const found = warehouseOptions.value.find((item) => item.id === warehouseId)
  const name = found?.name || ''
  tableData.value.forEach((r) => {
    if (r.productName) {
      r.warehouseId = warehouseId || null
      r.warehouse = name
      recalculate(r)
    }
  })
  persistDraft()
  if (name) ElMessage.success(`已批量设置仓库：${name}`)
}

function persistDraft() {
  const rows = tableData.value.filter((row: any) => row.productName && String(row.productName).trim())
  purchaseStore.savePurchaseOrderData({
    headerForm: {
      supplier: headerForm.supplier || '',
      supplierId: supplierId.value || '',
      documentDate: headerForm.documentDate,
      documentNumber: headerForm.documentNumber
    },
    tableData: rows.length > 0 ? rows : tableData.value,
    isAudited: false,
    isChecked: false
  })
}

function restoreDraftFromStore() {
  const savedData = purchaseStore.getPurchaseOrderData
  if (!savedData) return
  if (savedData.headerForm) {
    headerForm.supplier = savedData.headerForm.supplier || ''
    headerForm.documentDate = savedData.headerForm.documentDate || headerForm.documentDate
    headerForm.documentNumber = savedData.headerForm.documentNumber || headerForm.documentNumber
    const sid = savedData.headerForm.supplierId
    if (sid) supplierId.value = String(sid)
  }
  if (Array.isArray(savedData.tableData) && savedData.tableData.length > 0) {
    tableData.value = savedData.tableData.map((item: any) => ({
      productName: item.productName || '',
      productCode: item.productCode || '',
      spec: item.spec || '',
      attr: item.attr || '',
      unit: item.unit || '',
      warehouse: item.warehouse || '',
      warehouseId: item.warehouseId ?? null,
      price: item.price ?? '',
      quantity: item.quantity ?? '',
      amount: item.amount ?? '',
      taxRate: item.taxRate ?? '',
      taxAmount: item.taxAmount ?? '',
      total: item.total ?? '',
      remark: item.remark || '',
      key: item.key ?? null,
      goodsId: item.goodsId ?? null
    }))
    if (tableData.value.at(-1)?.productName) tableData.value.push(emptyLine())
  }
}

// DocumentForm 引用
const documentFormRef = ref<InstanceType<typeof DocumentForm> | null>(null)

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
  const cleaned = raw.trim()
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

  const num = Number(text)
  // 失焦时把值规整为数值或空
  row[field] = !text.trim() ? '' : Number.isFinite(num) && num >= 0 ? String(num) : text
  recalculate(row)
}
// 表格数据定义（需要在 computed 之前定义）
function emptyLine() {
  return {
    productName: '',
    productCode: '',
    spec: '',
    attr: '',
    unit: '',
    warehouse: '',
    warehouseId: null as string | null,
    price: '',
    quantity: '',
    amount: '',
    taxRate: '',
    taxAmount: '',
    total: '',
    remark: '',
    key: null,
    goodsId: null
  }
}
const tableData = ref([emptyLine()])
const hasProducts = computed(() => tableData.value.some(row => row.productName))

// 总条数和总合计（状态栏数据）
const totalCount = computed(
  () => tableData.value.filter((r: any) => r.productName && r.quantity > 0).length
)

const totalSum = computed(() => {
  const sum = tableData.value
    .filter((r) => r.productName)
    .reduce((sum, r) => sum + (Number(r.total) || 0), 0)
  return Number(sum.toFixed(4))
})

const documentNetAmount = computed(() => Number(tableData.value.filter(row => row.productName).reduce((sum, row) => sum + Number(row.amount || 0), 0).toFixed(4)))
watch(totalSum, value => { if (documentFormRef.value?.formdata) documentFormRef.value.formdata.actualAmount = value }, { immediate: true })

// 根据表格的行数，初始化一模一样长度的弹层可见性数组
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
  taxRate: '税率(%)',
  amount: '金额',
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
  const price = Number.isFinite(Number(row.price)) ? Number(row.price) : 0
  const qty = Number.isFinite(Number(row.quantity)) ? Number(row.quantity) : 0
  const rate = Number.isFinite(Number(row.taxRate)) ? Number(row.taxRate) : 0

  // 计算金额、税额、总计
  row.amount = +(price * qty - Number((price * qty * (Number(row.discount) || 0) / 100).toFixed(4))).toFixed(4)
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

  // 如果你状态栏的数据是 grid.status 那种结构
  if (grid?.status) {
    grid.status = [
      { text: '总条数', type: 'count', value: totalCount },
      { text: '总合计', type: 'sum', value: totalSum.toFixed(2) }
    ]
  }

  console.log(`状态栏已更新：总条数=${totalCount}，总合计=${totalSum.toFixed(2)}`)
}

// ====== OperationPopTable -> 表格 的回填（不影响你 ag-grid 的 handleProductConfirm）======
function handleTableProductConfirm(selected: any[]) {
  console.log('handleTableProductConfirm 被调用，selected:', selected, 'currentRowIndex:', currentRowIndex.value)
  if (!selected || selected.length === 0 || currentRowIndex.value === null) {
    console.warn('商品选择失败：selected为空或currentRowIndex为null')
    showProductPopup.value = false
    return
  }
  const original = tableData.value[currentRowIndex.value]
  if (!original) return
  const additions = purchaseSelectionRows(selected, original)
  tableData.value.splice(currentRowIndex.value, 1, ...additions as any[])
  additions.forEach(recalculate)
  if (tableData.value.at(-1)?.productName) tableData.value.push(emptyLine())
  showProductPopup.value = false
  currentRowIndex.value = null
  persistDraft()
}

// 仓库选项
// const warehouseOptions = ['1', '23', '九岁', '哈哈哈', '二仓']

// 点击"操作"按钮
function openProductPopup(index: number) {
  console.log('打开商品选择弹窗，行索引:', index)
  currentRowIndex.value = index
  showProductPopup.value = true
  console.log('currentRowIndex:', currentRowIndex.value, 'showProductPopup:', showProductPopup.value)
}

// 删除行
function deleteRow(index: number) {
  tableData.value.splice(index, 1)
  persistDraft()
  ElMessage.success('已移除该行')
}

// 注册 AG-Grid 社区模块
ModuleRegistry.registerModules([AllCommunityModule])

// 获取当前实例和路由
const instance = getCurrentInstance()
const router = useRouter()
const route = useRoute()

// 扩展 GridOptions 类型以支持 api
interface ExtendedGridOptions extends GridOptions {
  api?: GridApi
}

// 扩展 ColDef 类型以支持自定义属性
interface ExtendedColDef extends ColDef {
  dispose?: boolean
  [key: string]: any
}

// 采购单需要的字段
const purchaseOrderFields = [
  'documentCost', // 单据金额
  'actualAmount', // 实际金额
  'paidAmount', // 实付金额
  'documentFee', // 单据费用
  'settlementAccount', // 结算账户
  'relatedPerson', // 关联人员
  'logistics', // 物流信息
  'remarks' // 备注信息
]

// 头部表单数据
const headerForm = reactive({
  supplier: '',
  ...tradeDocumentDefaults('purchase')
})

// 初始化 Pinia store
const purchaseStore = usePurchaseStore()

// 定义响应式数据
const rowData = ref<any[]>([])

// 表单数据
const form = reactive({
  supplier: null as string | null // 供应商
})

// 商品弹窗控制
const showProductPopup = ref(false)
const currentRowIndex = ref<number | null>(null)

// 生成唯一ID的辅助函数
const getUniqid = () => {
  return Date.now().toString(36) + Math.random().toString(36).substring(2)
}

// Grid 配置
const grid = reactive({
  options: {
    theme: 'legacy',
    animateRows: true,
    rowSelection: 'multiple',
    enableCellTextSelection: true,
    ensureDomOrder: true,
    suppressMenu: false,
    singleClickEdit: true,
    suppressColumnVirtualisation: true, // 禁用列虚拟化，确保所有列都渲染
    suppressHorizontalScroll: false, // 允许水平滚动
    onCellEditingStopped: (params: any) => {
      // 单元格编辑停止后的处理
      grid.context.runHandleGrid()
    },
    api: undefined
  } as ExtendedGridOptions,
  context: {
    row: { uniqid: getUniqid(), key: null },
    runHandleGrid: () => {
      if (grid.options.api == null) {
        return false
      } else {
        handleGrid()
      }
    },
    componentParent: null as any // 将在 mounted 时设置
  },
  coldef: {
    suppressMenu: false,
    resizable: false, // 禁用列宽调整，使列宽固定
    singleClickEdit: true,
    suppressMovable: true
  } as ExtendedColDef,
  components: {
    dispose: Dispose,
    scheme: Scheme,
    storeroom: Storeroom,
    allowance: Allowance,
    taxRate: TaxRate,
    setter: Setter,
    operationButton: OperationButton,
    quickInput: QuickInput,
    company: Company,
    depot: Depot,
    storehouse: Storehouse,
    price: Price
  },
  getRowNodeId(row: any) {
    return row.uniqid
  },
  column: [
    {
      headerName: '序号',
      width: 50,
      field: 'sequence',
      headerComponent: 'dispose',
      headerComponentParams: { dispose: { key: 'bor' } },
      valueGetter: (params: any) => params.node.rowIndex + 1,
      hide: false,
      dispose: false
    },
    {
      headerName: '商品名称',
      width: 150,
      field: 'name',
      headerComponent: 'scheme',
      headerComponentParams: { dispose: { title: '商品名称' } },
      editable: true,
      cellEditor: 'quickInput',
      hide: false,
      dispose: true
    },
    {
      headerName: '商品编号',
      width: 120,
      field: 'number',
      hide: false,
      dispose: true
    },
    {
      headerName: '规格型号',
      width: 120,
      field: 'spec',
      hide: false,
      dispose: true
    },
    {
      headerName: '辅助属性',
      width: 120,
      field: 'attr',
      hide: false,
      dispose: true
    },
    {
      headerName: '单位',
      width: 120,
      field: 'unit',
      editable: true,
      cellEditor: 'company',
      hide: false,
      dispose: true
    },
    {
      headerName: '仓库',
      width: 120,
      field: 'warehouse',
      headerComponent: 'storeroom',
      headerComponentParams: {
        dispose: { title: '仓库', key: 'warehouseId', text: 'warehouse' }
      },
      cellRenderer: 'depot',
      cellRendererParams: {
        dispose: { key: 'warehouseId', text: 'warehouse' }
      },
      editable: true,
      cellEditor: 'storehouse',
      cellEditorParams: {
        dispose: { key: 'warehouseId', text: 'warehouse' }
      },
      hide: false,
      dispose: true
    },
    {
      headerName: '单价',
      width: 90,
      field: 'price',
      editable: true,
      cellEditor: 'price',
      cellEditorParams: {
        dispose: {
          model: 'bor',
          source: () => {
            return form.supplier
          }
        }
      },
      hide: false,
      dispose: true
    },
    {
      headerName: '数量',
      width: 90,
      field: 'nums',
      editable: true,
      hide: false,
      dispose: true
    },
    {
      headerName: '入库数量',
      width: 90,
      field: 'handle',
      hide: true,
      dispose: false
    },
    {
      headerName: '折扣率(%)',
      width: 90,
      field: 'discount',
      headerComponent: 'allowance',
      headerComponentParams: {
        dispose: { title: '折扣率(%)', key: 'discount' }
      },
      editable: true,
      hide: true,
      dispose: true
    },
    {
      headerName: '折扣额',
      width: 90,
      field: 'dsc',
      hide: true,
      dispose: true
    },
    {
      headerName: '金额',
      width: 120,
      field: 'total',
      hide: false,
      dispose: true
    },
    {
      headerName: '税率(%)',
      width: 90,
      field: 'tax',
      headerComponent: 'taxRate',
      headerComponentParams: {
        dispose: { title: '税率(%)', key: 'tax' }
      },
      editable: true,
      hide: false,
      dispose: true
    },
    {
      headerName: '税额',
      width: 90,
      field: 'tat',
      hide: false,
      dispose: true
    },
    {
      headerName: '价税合计',
      width: 120,
      field: 'tpt',
      hide: true,
      dispose: false
    },
    {
      headerName: '备注信息',
      width: 120,
      field: 'data',
      editable: true,
      hide: false,
      dispose: true
    },
    {
      headerName: '操作',
      width: 68,
      field: 'operation',
      cellRenderer: 'operationButton',
      pinned: 'right', // 固定在右侧
      hide: false,
      dispose: false,
      suppressSizeToFit: true, // 防止自动调整大小
      lockPosition: true // 锁定位置
    }
  ] as ExtendedColDef[],
  status: [
    { text: '总条数', type: 'count' },
    { text: '总合计', type: 'sum', key: 'tpt' }
  ]
}) as {
  options: ExtendedGridOptions
  context: any
  coldef: ExtendedColDef
  components: any
  getRowNodeId: (row: any) => string
  column: ExtendedColDef[]
  status: any[]
}

// 网格就绪事件
const onGridReady = (params: GridReadyEvent) => {
  grid.options.api = params.api
  // Note: columnApi 在 ag-Grid v31+ 已被弃用，所有功能都合并到 api 中

  // 优先级1: 检查是否需要接收传输数据（从其他页面跳转过来）
  if (route.query.dataTransfer === 'true' && params.api) {
    console.log('🔍 检测到数据传输请求，尝试从 Store 获取数据...')

    // 从 Pinia Store 获取传输数据
    const transferData = purchaseStore.getTransferData

    if (transferData) {
      console.log('📥 [PurchaseOrder] 接收到传输数据:', transferData)
      console.log('  - 来源:', transferData.from)
      console.log('  - 数据条数:', transferData.tableData?.length || 0)
      console.log('  - 时间戳:', transferData.timestamp)

      // 填充表头数据
      if (transferData.supplier) {
        headerForm.supplier = transferData.supplier
        form.supplier = transferData.supplier
      }
      if (transferData.documentDate) {
        headerForm.documentDate = transferData.documentDate
      }
      // A related document keeps its own number. Never copy it onto the new bill.

      // 填充表格数据
      if (transferData.tableData && Array.isArray(transferData.tableData)) {
        console.log('📋 开始填充表格数据，共', transferData.tableData.length, '条')

        // 先清空现有数据
        const allRows: any[] = []
        params.api.forEachNode((node: any) => {
          if (node.data) {
            allRows.push(node.data)
          }
        })
        if (allRows.length > 0) {
          console.log('🧹 清空现有数据，共', allRows.length, '条')
          params.api.applyTransaction({ remove: allRows })
        }

        // 添加新数据，确保每行有唯一ID
        const newRows = transferData.tableData.map((item: any) => ({
          ...item,
          uniqid: item.uniqid || getUniqid() // 保留原有ID或生成新ID
        }))

        params.api.applyTransaction({ add: newRows })

        // 重新计算网格数据
        handleGrid()

        const fromText = transferData.from === 'purchase-booking' ? '采购订单' : '其他页面'
        ElMessage.success(`✅ 已从${fromText}导入 ${newRows.length} 条数据`)

        // 接收完成后清空 Store 中的传输数据
        console.log('🧹 [Store] 清空传输数据')
        purchaseStore.clearTransferData()
        return // ✅ 只有在成功接收数据后才 return
      } else {
        console.warn('⚠️ 传输数据中没有表格数据')
        // 清空 Store
        console.log('🧹 [Store] 清空传输数据（无数据）')
        purchaseStore.clearTransferData()
        // ❌ 不 return，继续执行优先级2
      }
    } else {
      console.warn('⚠️ 检测到 dataTransfer=true 但没有传输数据，可能是从其他页面返回')
      console.warn('⚠️ 尝试从 Store 恢复之前保存的数据...')
      // ❌ 不 return，继续执行优先级2
    }
  }

  // 优先级2: 尝试从 Store 恢复之前保存的数据（返回本页面）
  const savedData = purchaseStore.getPurchaseOrderData
  if (savedData && params.api) {
    console.log('🔄 [PurchaseOrder] 检测到已保存的数据，恢复中...')
    console.log('  - 数据条数:', savedData.tableData?.length || 0)

    // 恢复表头数据
    if (savedData.headerForm.supplier) {
      headerForm.supplier = savedData.headerForm.supplier
      form.supplier = savedData.headerForm.supplier
    }
    if (savedData.headerForm.documentDate) {
      headerForm.documentDate = savedData.headerForm.documentDate
    }
    if (savedData.headerForm.documentNumber) {
      headerForm.documentNumber = savedData.headerForm.documentNumber
    }


    // 恢复表格数据
    if (
      savedData.tableData &&
      Array.isArray(savedData.tableData) &&
      savedData.tableData.length > 0
    ) {
      // 清空现有数据
      const allRows: any[] = []
      params.api.forEachNode((node: any) => {
        if (node.data) {
          allRows.push(node.data)
        }
      })
      if (allRows.length > 0) {
        params.api.applyTransaction({ remove: allRows })
      }

      // 恢复数据
      const restoredRows = savedData.tableData.map((item: any) => ({
        ...item,
        uniqid: item.uniqid || getUniqid()
      }))

      params.api.applyTransaction({ add: restoredRows })

      // 重新计算网格数据
      handleGrid()

      console.log('✅ [PurchaseOrder] 已恢复 ' + restoredRows.length + ' 条数据')
      // 静默恢复数据，不显示提示信息
    } else {
      // 如果没有表格数据，添加一行空白
      addGridRow(params.api)
    }
    return
  }

  // 优先级3: 正常初始化：添加一行空白数据
  if (params.api) {
    console.log('🆕 [PurchaseOrder] 初始化空白表格')
    addGridRow(params.api)
  }
}

// 添加新行
const addGridRow = (api: GridApi) => {
  const newRow = {
    uniqid: getUniqid(),
    key: null,
    sequence: 0,
    name: '',
    number: '',
    spec: '',
    attr: '',
    unit: '',
    warehouse: '',
    warehouseId: null,
    price: 0,
    nums: 0,
    handle: 0,
    discount: 0,
    dsc: 0,
    total: 0,
    tax: 13, // 默认税率 13%
    tat: 0,
    tpt: 0,
    data: '',
    goodsType: 0
  }
  api.applyTransaction({ add: [newRow] })
}

// 处理表格数据变化
const handleGrid = () => {
  if (!grid.options.api) return

  const allRows: any[] = []
  grid.options.api.forEachNode((node: any) => {
    if (node.data) {
      allRows.push(node.data)
    }
  })

  // 计算每行的金额、税额、价税合计
  allRows.forEach((row) => {
    if (row.key != null) {
      // 金额 = 单价 * 数量
      const price = parseFloat(row.price) || 0
      const nums = parseFloat(row.nums) || 0
      row.total = price * nums

      // 折扣额 = 金额 * 折扣率
      const discount = parseFloat(row.discount) || 0
      row.dsc = row.total * (discount / 100)

      // 折后金额
      const discountedTotal = row.total - row.dsc

      // 税额 = 折后金额 * 税率
      const taxRate = parseFloat(row.tax) || 0
      row.tat = discountedTotal * (taxRate / 100)

      // 价税合计 = 折后金额 + 税额
      row.tpt = discountedTotal + row.tat
    }
  })

  // 刷新表格显示
  grid.options.api.refreshCells()

  // 同步数据到 Pinia store，用于底部表单的单据金额计算
  syncGridDataToStore(allRows)

  // 确保至少有一个空行用于输入
  const hasEmptyRow = allRows.some((row) => row.key == null)
  if (!hasEmptyRow) {
    addGridRow(grid.options.api)
  }
}

/**
 * 同步表格数据到 Pinia store
 * 用于实时更新底部表单的单据金额
 */
const syncGridDataToStore = (allRows: any[]) => {
  // 只同步有效的商品行（key 不为 null 的行）
  const validRows = allRows.filter((row) => row.key != null)
  purchaseStore.setItems(validRows)
  console.log('同步数据到 store，有效商品数:', validRows.length)
}

// 获取状态栏的值
const getStatusValue = (item: any) => {
  if (!grid.options.api) return 0

  const allRows: any[] = []
  grid.options.api.forEachNode((node: any) => {
    if (node.data && node.data.key != null) {
      allRows.push(node.data)
    }
  })

  if (item.type === 'count') {
    return allRows.length
  } else if (item.type === 'sum' && item.key) {
    return allRows
      .reduce((sum, row) => {
        return sum + (parseFloat(row[item.key]) || 0)
      }, 0)
      .toFixed(2)
  }
  return 0
}

// Setter 组件的点击事件
const onSetterClick = (cell: any) => {
  console.log('Setter clicked:', cell)
  // 这里可以打开商品选择对话框
  // 示例：打开商品列表弹窗，选择商品后填充到当前行
}

// Scheme 组件的切换事件（扫码模式切换）
const onSchemeChange = (isScanning: boolean) => {
  console.log('Scheme changed to:', isScanning ? '扫码模式' : '常规模式')
  // 这里可以切换输入模式
}

// QuickInput 组件的回车事件
const onQuickEnter = (value: string, rowIndex: number) => {
  console.log('Quick enter:', value, 'at row:', rowIndex)
  // 这里可以根据输入值（商品编码、条码等）查询商品信息并填充
}

/**
 * 处理打开商品选择弹窗
 * @param payload 包含行索引、行数据和 API 的对象
 */
const handleOpenProductPopup = (payload: any) => {
  console.log('打开商品选择弹窗:', payload)
  currentRowIndex.value = payload.rowIndex
  showProductPopup.value = true
}

/**
 * 处理商品选择弹窗关闭
 */
const handleProductPopupClose = () => {
  console.log('关闭商品选择弹窗')
  showProductPopup.value = false
}

/**
 * 处理商品选择确认
 * @param selectedProducts 选中的商品列表
 */
const handleProductConfirm = (selectedProducts: any[]) => {
  console.log('=== 开始处理商品确认 ===')
  console.log('选中的商品:', selectedProducts)
  console.log('当前行索引:', currentRowIndex.value)
  console.log('Grid API 状态:', !!grid.options.api)

  if (!grid.options.api || currentRowIndex.value === null) {
    console.warn('Grid API 未初始化或未选择行')
    return
  }

  // 获取当前行节点
  const rowNode = grid.options.api.getDisplayedRowAtIndex(currentRowIndex.value)
  console.log('当前行节点:', rowNode)
  console.log('当前行数据:', rowNode?.data)

  if (rowNode && selectedProducts.length > 0) {
    // 取第一个选中的商品填充当前行
    const firstProduct = selectedProducts[0]
    console.log('第一个商品数据:', firstProduct)

    // 更新当前行数据
    const updatedData = {
      ...rowNode.data,
      key: firstProduct.id,
      name: firstProduct.name,
      number: firstProduct.code,
      spec: firstProduct.model,
      attr: firstProduct.category,
      unit: firstProduct.unit,
      price: firstProduct.purchasePrice,
      price2: firstProduct.salePrice,
      barcode: firstProduct.barcode,
      nums: firstProduct.quantity || 1
    }
    console.log('更新后的行数据:', updatedData)
    rowNode.setData(updatedData)

    // 如果选择了多个商品，为其他商品添加新行
    for (let i = 1; i < selectedProducts.length; i++) {
      const product = selectedProducts[i]
      const newRow = {
        uniqid: getUniqid(),
        key: product.id,
        name: product.name,
        number: product.code,
        spec: product.model,
        attr: product.category,
        unit: product.unit,
        price: product.purchasePrice,
        price2: product.salePrice,
        barcode: product.barcode,
        nums: product.quantity || 1
      }

      // 在当前行后插入新行
      console.log(`添加第 ${i} 个商品:`, newRow)
      const result = grid.options.api.applyTransaction({
        add: [newRow],
        addIndex: currentRowIndex.value + i
      })
      console.log('添加结果:', result)
    }

    // 重新计算网格数据
    console.log('调用 handleGrid 重新计算')
    handleGrid()
    console.log('=== 商品确认处理完成 ===')
  }

  // 关闭弹窗并重置状态
  showProductPopup.value = false
  currentRowIndex.value = null
}

// 供应商选择功能已由 SupplierSelect 组件实现，不再需要此函数

/**
 * 保存按钮处理函数
 */
const savingPurchase = ref(false)
const missingStep = computed(() => {
  if (!supplierId.value) return '请选择供应商。'
  if (!headerForm.documentDate) return '请填写单据日期。'
  const index = tableData.value.findIndex(row => row.productName && !row.warehouseId)
  if (index >= 0) return '请选择第 ' + (index + 1) + ' 行的入库仓库。'
  return ''
})
const nextStep = computed(() => missingStep.value || '保存后可上传附件、核对数量，审核后才会入库。')
async function handleSave() {
  if (savingPurchase.value || !documentFormRef.value) return
  savingPurchase.value = true
  try {
    const payload = purchaseEntryPayload(headerForm, String(supplierId.value || ''), tableData.value, documentFormRef.value.formdata)
    const response = await PurchaseNoteAPI.addPurchaseNote(payload)
    if (response.code !== 10000 || !response.data) throw new Error(response.message || '采购草稿保存失败')
    const savedNumber = payload.purchaseNoteBuyDTO.number
    purchaseStore.clearPurchaseOrderData()
    purchaseStore.reset()
    supplierId.value = null
    batchWarehouseId.value = null
    headerForm.supplier = ''
    Object.assign(headerForm, tradeDocumentDefaults('purchase'))
    tableData.value = [emptyLine()]
    Object.assign(documentFormRef.value.formdata, { actualAmount: 0, paidAmount: 0, documentFee: 0, documentAttachment: [], remarks: '', settlementAccount: '', relatedPerson: '', logistics: { key: 'auto', name: '自动识别', number: '' } })
    try {
      const failure = await router.push({ path: '/purchase-order-report', query: { number: savedNumber, receipt: String(response.data) } })
      if (failure) throw failure
      ElMessage.success('采购草稿已保存，请核对到货信息')
    } catch {
      ElMessage.warning('草稿已保存，请到采购单列表中查找 ' + savedNumber + ' 继续核对。')
    }
  } catch (error) { ElMessage.error(error instanceof Error ? error.message : '采购草稿保存失败') }
  finally { savingPurchase.value = false }
}

// 在组件挂载后的操作
usePageRevisit(() => Promise.all([loadSupplierOptions(), loadWarehouseOptions()]))
onMounted(async () => {
  if (instance) {
    grid.context.componentParent = {
      quickEnter: onQuickEnter,
      handleOpenProductPopup: handleOpenProductPopup
    }
  }
  await Promise.all([loadSupplierOptions(), loadWarehouseOptions()])
  restoreDraftFromStore()
  await nextTick()
  if (documentFormRef.value?.formdata) Object.assign(documentFormRef.value.formdata, { actualAmount: totalSum.value, paidAmount: 0, documentFee: 0 })
})

onBeforeUnmount(() => {
  persistDraft()
})
</script>

<style scoped>
.table-wrapper {
  max-height: 500px;
  overflow-y: auto; /* 超出时出现纵向滚动条 */
  border: 1px solid #ebeef5; /* 与 el-table 边框融合 */
  border-radius: 4px;
  background-color: white;
}
/* 可编辑单元格通用样式 */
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
.page-container {
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 0; /* 去掉间隔，让表格和表单紧密连接 */
}

.table-section {
  position: relative; /* 为审核标记提供定位上下文 */
  background-color: white;
  border-radius: 8px 8px 0 0; /* 只保留顶部圆角 */
  padding: 20px;
  padding-bottom: 10px; /* 减少底部内边距 */
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.entry-next {
  position: sticky;
  bottom: 0;
  z-index: 4;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 14px 18px;
  border-top: 1px solid var(--el-border-color-light);
  border-radius: 0 0 8px 8px;
  background: var(--el-bg-color);
}
.entry-next span {
  display: block;
  margin-top: 4px;
  color: var(--el-text-color-regular);
  font-size: 13px;
}

/* 表单和按钮行 */
.header-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 15px;
  gap: 20px;
}

/* 左侧表单字段 */
.header-form {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  flex: 1;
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

/* 供应商输入框 */
.supplier-input {
  width: 240px;
}

.supplier-input :deep(.el-input__inner) {
  cursor: pointer;
}

.search-icon {
  cursor: pointer;
  color: #409eff;
}

/* 单据日期 */
.date-input {
  width: 160px;
}

/* 单据编号 */
.number-input {
  width: 180px;
}

/* AG-Grid 主题样式 */
.ag-theme-alpine {
  --ag-header-height: 40px;
  --ag-row-height: 40px;
  --ag-header-background-color: #f5f7fa;
  --ag-odd-row-background-color: #fafbfc;
  --ag-border-color: #e4e7ed;
}

@media (max-width: 1280px) {
  .header-row, .header-form { flex-wrap: wrap; gap: 10px; min-width: 0; }
  .header-form { flex-basis: 100%; }
}
@media (max-width: 720px) {
  .page-container, .table-section { min-width: 0; max-width: 100%; box-sizing: border-box; }
  .header-form { display: grid; grid-template-columns: minmax(0, 1fr); }
  .form-item { min-width: 0; display: grid; grid-template-columns: 64px minmax(0,1fr); }
  .form-item > :not(label) { width: 100% !important; min-width: 0; }
  .entry-next .el-button { width: 100%; }
}

</style>
