<template>
  <el-dialog
    v-model="innerVisible"
    fullscreen
    :close-on-click-modal="false"
    class="sb-detail-dialog"
    title="单据详情"
  >
    <!-- 顶部工具栏 -->
    <div class="toolbar">
      <div class="left">
        <el-popover v-model:visible="chooseCustomer" placement="bottom-start" trigger="click" width="640">
          <template #reference>
            <el-button :disabled="readOnlyOrder">{{ customerModel.name || '选择客户' }}</el-button>
          </template>
          <SalesCustomerPicker :options="customers" :loading="choiceLoading" :error="choiceError"
            @search="row=>{ customerModel=row; chooseCustomer=false }" />
        </el-popover>

        <!-- 单据日期 -->
        <el-form-item label="单据日期" class="compact-item">
          <el-date-picker
            v-model="header.documentDate" :disabled="readOnlyOrder"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width: 200px"
          />
        </el-form-item>

        <!-- 单据编号 -->
        <el-form-item label="单据编号" class="compact-item">
          <el-input
            v-model="header.documentNumber" :disabled="readOnlyOrder"
            placeholder="请输入单据编号"
            style="width: 240px"
          />
        </el-form-item>
      </div>

      <div class="right">
        <!-- 审核通过时：显示 生成 + 反审核 -->
        <template v-if="isApproved">
          <el-dropdown :disabled="!ready || verifyLoading">
            <el-button type="primary">
              生成
              <el-icon class="el-icon--right"><ArrowDown /></el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="generateTo('sale')">销售单</el-dropdown-item>
                <el-dropdown-item @click="generateTo('purchase')">采购订单</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>

          <el-button class="ml8" :disabled="!ready || saveLoading" @click="toggleApprove" :loading="verifyLoading">反审核</el-button>
        </template>

        <!-- 未审核时：显示 保存 + 审核（隐藏"生成"） -->
        <template v-else>
          <el-button type="primary" :disabled="readOnlyOrder || !tableData.length" @click="save" :loading="saveLoading">保存</el-button>
          <el-button class="ml8" :disabled="!ready || saveLoading" @click="toggleApprove" :loading="verifyLoading">审核</el-button>
        </template>
      </div>
    </div>

    <!-- 分割线 -->
    <div class="divider"></div>

    <!-- 主体内容 -->
    <div class="main">
      <!-- 表格部分 -->
      <div class="table-wrap">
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
          <el-table-column v-if="!readOnlyOrder" label="操作" width="100" align="center">
            <template #default="scope">
              <el-button
                v-if="!scope.row.productName"
                type="text"
                size="small"
                @click="openProductPopup(scope.$index)"
              >
                添加商品
              </el-button>
              <el-button v-else type="text" size="small" @click="deleteRow(scope.$index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </template>
          </el-table-column>

          <!-- 商品名称（表头带常规/扫码开关） -->
          <el-table-column v-if="visibleColumns.productName" label="商品名称" align="center">
            <template #header>
              <div class="flex-center">
                <span>商品名称</span>
                <el-switch
                  v-model="scanMode"
                  size="small"
                  inline-prompt
                  active-text="扫码"
                  inactive-text="常规"
                  style="margin-left: 6px"
                />
              </div>
            </template>
            <template #default="{ row }">{{ row.productName }}</template>
          </el-table-column>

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
          <el-table-column v-if="visibleColumns.warehouse" label="仓库" align="center" min-width="176">
            <template #header>
              <span v-if="readOnlyOrder">仓库</span>
              <el-select-v2 v-else :model-value="undefined" filterable :options="warehouseOptions" placeholder="批量选择仓库"
                aria-label="批量选择仓库" :loading="choiceLoading" @change="id=>tableData.forEach(row=>{if(row.productName)row.warehouse=id})" />
            </template>
            <template #default="{row}">
              <el-select-v2 v-if="row.productName" v-model="row.warehouse" :disabled="readOnlyOrder" filterable :options="warehouseOptions"
                aria-label="销售仓库" placeholder="选择仓库" :loading="choiceLoading" />
            </template>
          </el-table-column>

          <!-- 单价 -->
          <el-table-column label="单价" align="center">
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
          <el-table-column label="数量" align="center">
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

          <el-table-column
            v-if="visibleColumns.amount"
            prop="warenumber"
            label="出库数量"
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
          <el-table-column label="税率(%)" align="center">
            <!-- 表头：标题 + 批量按钮 -->
            <template #header>
              <div class="flex-center">
                <span>税率(%)</span>
                <el-button type="text" size="small" v-if="!readOnlyOrder" @click="showTaxBatch = true">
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
          <el-table-column label="备注信息" align="center">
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

        <!-- 商品选择弹窗 -->
        <OperationPopTable
          v-if="showProductPopup"
          @confirm="handleTableProductConfirm"
          @close="showProductPopup = false"
        />

        <!-- 已审核印章 -->
        <transition name="fade-zoom">
          <div v-if="isApproved" class="approved-stamp">已审核</div>
        </transition>

        <!-- 状态栏 -->
        <div class="grid-status">
          <span class="status-item">总条数: {{ totalCount }}</span>
          <span class="status-item">总合计: {{ totalSum }}</span>
        </div>
      </div>

      <div class="divider"></div>

      <!-- 底部表单 -->
      <DocumentForm ref="documentFormRef" :key="footerKey" :fields="purchaseBookFields" :amount="netAmount" :amount-precision="4" :computed-amounts="true" :disabled="readOnlyOrder" />
    </div>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="innerVisible = false">关闭</el-button>
        <el-button type="primary" :disabled="readOnlyOrder || !tableData.length" @click="save">保存</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted, getCurrentInstance } from 'vue'
import { Search, ArrowDown } from '@element-plus/icons-vue'
import { copyApprovedOrder } from '../orderCopy'
import SalesCustomerPicker from '../SalesCustomerPicker.vue'
import { orderAmounts, orderFooter, restoreOrderFooter, reviewedLines } from './orderEditor'
import { useSalesChoices, orderItems } from '../salesChoices'

const {customers, warehouseOptions, frame:choiceFrame, load:loadChoices, loading:choiceLoading, error:choiceError}=useSalesChoices('order')
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import { Setting, Edit, Delete, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { nextTick } from 'vue'
import DocumentForm from '@/components/documentform/DocumentForm.vue'
import { useRouter } from 'vue-router'


// 导入API
import salesBookApi, {
  type SaleOrderData,
  type SaleOrderDetailData,
  type SaleOrderVerifyRequest
} from '@/apis/sales/booking/salesBookApi'

// 定义表格行数据类型
interface TableDataRow {
  goodsId?:string
  discount?:number
  productName: string
  productCode: string
  spec: string
  attr: string
  unit: string
  warehouse: string
  price: number | string
  quantity: number | string
  warenumber: number | string
  amount: number | string
  taxRate: number | string
  taxAmount: number | string
  total: number | string
  remark: string
}

// 日期格式化函数
const formatDateTime = (dateString: string): string => {
  if (!dateString) return ''
  // 将 YYYY-MM-DD 格式转换为 YYYY-MM-DDTHH:mm:ss 格式
  return `${dateString}T00:00:00`
}

// 日期格式化函数（仅日期部分）
const formatDateOnly = (dateString: string): string => {
  if (!dateString) return ''
  // 提取日期部分，去掉时间部分
  return dateString.split('T')[0]
}

// 加载状态
const saveLoading = ref(false)
const verifyLoading = ref(false)

const router = useRouter()

/* 审核状态 */
const isApproved = ref(false)
const ready = ref(false)
const readOnlyOrder = computed(() => !ready.value || isApproved.value || saveLoading.value || verifyLoading.value)
const documentFormRef = ref<InstanceType<typeof DocumentForm> | null>(null)
const savedFields = ref('')
function currentFields() {
  return JSON.stringify([customerModel.value.id, header.documentNumber, header.documentDate,
    orderItems(tableData.value), orderFooter(documentFormRef.value?.formdata,header.documentDate)])
}

const toggleApprove = async () => {
  if(!ready.value || verifyLoading.value || saveLoading.value)return
  if(savedFields.value!==currentFields()){
    ElMessage.warning('请先保存修改，再审核销售订单')
    return
  }
  if (!props.record?.id) {
    ElMessage.error('单据ID不存在')
    return
  }

  try {
    verifyLoading.value = true
    const num = isApproved.value ? 0 : 1 // 当前已审核则反审核，未审核则审核
    const response = await salesBookApi.verifySaleOrders({
      ids: [props.record.id],
      versions: { [props.record.id]: props.record.version || '' },
      num
    })
    if (response.code === 10000) {
      isApproved.value = !isApproved.value
      ElMessage.success(isApproved.value ? '审核成功' : '反审核成功')
      emit('save', { ...props.record, examine: isApproved.value ? 1 : 0 })
    } else {
      ElMessage.error(response.message || '操作失败')
    }
  } catch (error) {
    console.error('操作失败:', error)
    ElMessage.error('操作失败')
  } finally {
    verifyLoading.value = false
  }
}

/* 生成下拉：携带数据并跳转 */
function generateTo(type:'sale'|'purchase'){
  return copyApprovedOrder(router,props.record?.id,type)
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

/** 单行选择确认 */
function handleWarehouseConfirm(selected: any) {
  if (!selected || currentWarehouseIndex.value === null) return
  const row = tableData.value[currentWarehouseIndex.value]
  row.warehouse = selected.name || selected.warehouseName || ''
  rowPopoverVisible.value[currentWarehouseIndex.value] = false
  ElMessage.success(`已选择仓库：${row.warehouse}`)
}

/** 批量选择确认 */
function handleBatchWarehouseSelect(selected: any) {
  if (!selected) return
  const selectedName = selected.name || selected.warehouseName || ''
  tableData.value.forEach((r) => {
    if (r.productName) r.warehouse = selectedName
  })
  batchWarehouseVisible.value = false
  ElMessage.success(`已批量设置仓库：${selectedName}`)
}

// ① 先定义表格数据
const tableData = ref<TableDataRow[]>([
  {
    productName: '',
    productCode: '',
    spec: '',
    attr: '',
    unit: '',
    warehouse: '',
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
  warenumber: '出库数量',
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
  const price = parseFloat(row.price as string) || 0
  const qty = parseFloat(row.quantity as string) || 0
  const rate = parseFloat(row.taxRate as string) || 0

  // 计算金额、税额、总计
  Object.assign(row,orderAmounts(price,qty,Number(row.discount || 0),rate))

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

// ====== OperationPopTable -> 表格 的回填 ======
function handleTableProductConfirm(selected: any[]) {
  if (!selected || selected.length === 0 || currentRowIndex.value === null) {
    showProductPopup.value = false
    return
  }
  const first = selected[0]
  const row = tableData.value[currentRowIndex.value]

  // 适配你的商品结构字段名（如有不同自己改一下）
  row.goodsId = String(first.id || '')
  row.productName = first.name
  row.productCode = first.code
  row.spec = first.model || ''
  row.attr = first.selectedAttr || ''
  row.unit = first.unit || ''
  row.warehouse = row.warehouse || '' // 不覆盖已有仓库
  row.price = first.salePrice ?? first.sell ?? 0
  row.quantity = first.quantity ?? 1
  row.taxRate = row.taxRate ?? 13

  recalculate(row)
  const more=selected.slice(1).map(item=>{
    const line={...row, goodsId:String(item.id || ''), productName:item.name, productCode:item.code,
      unit:item.unit || '', attr:item.selectedAttr || '', spec:item.model || '', quantity:item.quantity ?? 1,
      price:item.salePrice ?? item.sell ?? 0, remark:''}
    recalculate(line)
    return line
  })
  if(more.length)tableData.value.splice(currentRowIndex.value+1,0,...more)
  showProductPopup.value = false

  // 保证最后一行始终为空行
  const last = tableData.value[tableData.value.length - 1]
  if (last && last.productName) {
    tableData.value.push({
      productName: '',
      productCode: '',
      spec: '',
      attr: '',
      unit: '',
      warehouse: '',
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

  ElMessage.success('已删除该行')
}

// 商品弹窗控制
const showProductPopup = ref(false)
const currentRowIndex = ref<number | null>(null)

const footerKey = ref(0)
const purchaseBookFields = [
  'documentCost', // 单据金额
  'actualAmount', // 实际金额
  'relatedPerson', // 关联人员
  'arrivalDate', // 到货日期
  'logistics', // 物流信息
  'documentAttachment', // 单据附件
  'remarks' // 备注信息
]

/* props & emits */
interface Props {
  visible: boolean
  record?: SaleOrderData | null
}
const props = defineProps<Props>()
const emit = defineEmits(['update:visible', 'save'])

/* v-model:visible */
const innerVisible = computed({
  get: () => props.visible,
  set: (v) => emit('update:visible', v)
})

/* 客户组件 */
const chooseCustomer=ref(false)
const customerModel = ref({id:'',name:''})
const header = reactive({
  documentDate: '',
  documentNumber: ''
})

// 总条数和总合计（状态栏数据）
const totalCount = computed(
  () => tableData.value.filter((r: any) => r.productName && r.quantity > 0).length
)

const netAmount = computed(() => tableData.value.reduce((sum,row) => sum + Number(row.amount || 0), 0))
const totalSum = computed(() => {
  const sum = tableData.value
    // 只统计有商品的行
    .filter((r) => r.productName)
    // 累加每一行的价税合计
    .reduce((acc, r) => acc + (Number(r.total) || 0), 0)

  return sum.toFixed(4)
})

watch([totalSum,documentFormRef], () => {
  if(documentFormRef.value)documentFormRef.value.formdata.actualAmount=Number(totalSum.value)
})

let loadSequence = 0
watch(
  () => props.visible ? props.record : null,
  async (newRecord) => {
    const sequence=++loadSequence
    ready.value=false
    if (newRecord && newRecord.id) {
      footerKey.value++
      isApproved.value=newRecord.examine===1
      tableData.value=[]
      customerModel.value={id:'',name:''}
      void loadChoices()
      try {
        const response = await salesBookApi.getSaleOrderInfo({ number: newRecord.number })
        if (response.code === 10000 && response.data) {
          if(sequence!==loadSequence)return
          const detailList = reviewedLines(newRecord,response.data)
          // 将详情数据转换为表格数据
          tableData.value = detailList.map(
            (item: SaleOrderDetailData) =>
              ({
                goodsId: String(item.goods || ''),
                productName: item.goodsName || item.goods || '',
                productCode: item.goodsNumber || '',
                spec: '', // 需要根据实际情况映射
                attr: item.attr || '',
                unit: item.unit || '',
                warehouse: item.warehouse || '',
                price: item.price || 0,
                quantity: item.nums || 0, discount:item.discount || 0,
                warenumber: item.handle || 0,
                amount: item.total || 0,
                taxRate: item.tax || 0,
                taxAmount: item.tat || 0,
                total: item.tpt || 0,
                remark: item.data || ''
              }) as TableDataRow
          )

          // 填充表头 - 格式化日期显示
          header.documentDate = formatDateOnly(newRecord.time || '')
          header.documentNumber = newRecord.number || ''

          // 设置审核状态
          isApproved.value = newRecord.examine === 1

          // 设置客户信息
          if (newRecord.customer) {
            customerModel.value = { id:newRecord.customer, name: newRecord.customerName || newRecord.customer }
          }
          await nextTick()
          if(sequence!==loadSequence || !documentFormRef.value)return
          restoreOrderFooter(documentFormRef.value.formdata,newRecord)
          await nextTick()
          if(sequence!==loadSequence)return
          savedFields.value=currentFields()
          ready.value=true
        } else {
          ElMessage.error(response.message || '获取详情失败')
        }
      } catch (error) {
        console.error('加载详情失败:', error)
        if(sequence===loadSequence)ElMessage.error('订单详情已变化或读取失败，请刷新列表后重新打开')
      }
    }
  },
  { immediate: true }
)

/* 保存 */
const save = async () => {
  if(readOnlyOrder.value || !props.record?.id)return
  const {pending,...footer}=orderFooter(documentFormRef.value?.formdata,header.documentDate)
  if(pending){ ElMessage.warning('附件尚未上传成功，请重新上传或移除');return }
  const saveData: SaleOrderData = {
    id: props.record?.id,
    customer: customerModel.value.id,
    items:orderItems(tableData.value),
    time: formatDateTime(header.documentDate), // 格式化日期时间
    number: header.documentNumber,
    total: parseFloat(totalSum.value),
    actual: parseFloat(totalSum.value),
    examine: isApproved.value ? 1 : 0,
    state: 0, // 未出库
    ...footer,
    version: props.record.version,
    frame: props.record.frame
  }

  try {
    saveLoading.value = true
    let response
    if (saveData.id) {
      response = await salesBookApi.updateSaleOrder(saveData)
    } else {
      response = await salesBookApi.addSaleOrder(saveData)
    }

    if (response.code === 10000) {
      ElMessage.success('保存成功')
      emit('save', saveData)
      innerVisible.value = false
    } else {
      ElMessage.error(response.message || '保存失败')
    }
  } catch (error) {
    console.error('保存失败:', error)
    ElMessage.error('保存失败')
  } finally {
    saveLoading.value = false
  }
}
</script>

<style scoped>
/* ===== 按钮图标黑白化风格 ===== */
:deep(.el-button) {
  color: #333; /* 图标和文字黑色 */
}

:deep(.el-button:hover) {
  color: #000; /* 悬浮时稍微深一点 */
  background-color: #f5f5f5;
}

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

/* ===== 弹窗整体布局 ===== */
.sb-detail-dialog :deep(.el-dialog__body) {
  display: flex;
  flex-direction: column;
  height: 100vh; /* 全屏高度 */
  padding: 0 16px;
  box-sizing: border-box;
}

/* 顶部工具栏固定 */
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  flex-shrink: 0;
  border-bottom: 1px solid #ebeef5;
}
.toolbar .left {
  display: flex;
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
  flex: 1;
  overflow-y: auto;
  min-height: 300px;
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

/* 审核印章位置随全屏调整 */
.approved-stamp {
  position: absolute;
  bottom: 80px;
  right: 40px;
  padding: 12px 32px;
  font-size: 28px;
  font-weight: bold;
  color: #e74c3c;
  border: 4px solid #e74c3c;
  border-radius: 8px;
  background-color: rgba(255, 255, 255, 0.95);
  transform: rotate(-15deg);
  box-shadow: 0 4px 12px rgba(231, 76, 60, 0.3);
  pointer-events: none;
  z-index: 10;
  letter-spacing: 4px;
  font-family: 'Microsoft YaHei', 'SimHei', sans-serif;
  animation: stamp-appear 0.4s ease-out;
}

/* 动画 */
.fade-zoom-enter-active,
.fade-zoom-leave-active {
  transition: all 0.3s ease;
}
.fade-zoom-enter-from,
.fade-zoom-leave-to {
  transform: scale(0.8);
  opacity: 0;
}

/* 底部按钮 */
.dialog-footer {
  display: flex;
  justify-content: flex-end;
  padding: 10px 0;
  gap: 10px;
}
</style>

<style scoped>.party-selector.el-button{width:auto!important;min-width:100px;padding:8px 12px;gap:6px}</style>
