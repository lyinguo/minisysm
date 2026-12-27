<template>
  <div v-if="!reviewId" ref="entry" class="page-container sales-issue" aria-label="销售单录入">
    <el-alert v-if="orgTreeError" :title="orgTreeError" type="error" :closable="false" show-icon><el-button link @click="loadOrgOptions">重新加载组织</el-button></el-alert>
    <el-alert v-if="sourceOrder" type="info" :closable="false" show-icon
      :title="'来源订单 ' + sourceOrder.number + (tableData.length ? ' · 未发部分保留在订单中，审核销售单后才扣库存。' : ' · 需核实组织、客户和发货仓库后才能开单。')" />
    <!-- 商品表格区域 -->
    <div class="table-section">
      <!-- 表单和按钮行 -->
      <div class="header-row">
        <div class="items-title">
          <h3>开单信息</h3>
          <el-button v-if="tableData.length || customerId || savedId || sourceOrder" :disabled="saving || choiceLoading" @click="startNewSale">新开一单</el-button>
        </div>
        <el-form
          ref="headerFormRef"
          :model="headerForm"
          :rules="headerFormRules"
          class="header-form"
          label-position="top"
          @submit.prevent
        >
          <!-- 所属组织 -->
          <el-form-item label="本单所属组织" prop="frame" class="form-item">
            <el-tree-select
              v-model="headerForm.frame" :disabled="!!sourceOrder || saving || !userStore.getUser?.roles?.includes('ROLE_ADMIN')"
              :data="orgTreeOptions"
              :props="orgTreeProps"
              placeholder="请选择所属组织"
              check-strictly
              clearable
              class="org-select"
            />
          </el-form-item>

          <!-- 客户 -->
          <el-form-item label="客户" prop="customer" class="form-item">
            <el-input
              v-model="headerForm.customer" :disabled="!!sourceOrder || posting"
              placeholder="请选择客户"
              readonly
              clearable
              class="customer-select"
              style="cursor: pointer"
              @click="!sourceOrder && (showCustomerDialog = true)"
              @keydown.enter="!sourceOrder && (showCustomerDialog = true)"
              @clear="handleClearCustomer"
            >
              <template #suffix>
                <el-icon @click.stop="!sourceOrder && (showCustomerDialog = true)" style="cursor: pointer">
                  <ArrowDown />
                </el-icon>
              </template>
            </el-input>
          </el-form-item>

          <!-- 单据日期 -->
          <el-form-item label="单据日期" prop="documentDate" class="form-item">
            <el-date-picker
              v-model="headerForm.documentDate"
              :disabled="posting"
              type="date"
              placeholder="请选择日期"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
              class="date-input"
            />
          </el-form-item>

          <!-- 单据编号 -->
          <el-form-item label="单据编号" prop="documentNumber" class="form-item">
            <el-input
              readonly :title="headerForm.documentNumber" :model-value="headerForm.documentNumber"
              placeholder="自动生成"
              class="number-input"
            />
          </el-form-item>
        </el-form>

        <!-- 客户搜索对话框 -->
        <el-dialog
          v-model="showCustomerDialog"
          title="客户搜索"
          width="min(720px, 96vw)"
          append-to-body
          :close-on-click-modal="false"
          :modal="true"
          destroy-on-close
        >
          <div @click.stop @mousedown.stop @mouseup.stop>
            <SalesCustomerPicker :options="customers" :loading="choiceLoading" :error="choiceError" @search="handleCustomerSearch" />
          </div>
          <template #footer>
            <div @click.stop @mousedown.stop @mouseup.stop>
              <el-button @click="showCustomerDialog = false">关闭</el-button>
            </div>
          </template>
        </el-dialog>
      </div>

      <div class="items-title">
        <h3>商品明细 <small v-if="tableData.length">{{ tableData.length }} 行</small></h3>
        <template v-if="tableData.length">
          <el-button v-if="!sourceOrder" type="primary" :icon="Plus" :disabled="saving" @click="openProductPopup">继续添加商品</el-button>
          <el-button v-if="!sourceOrder" :disabled="saving" @click="showTaxBatch = true">批量设税率</el-button>
          <el-button :icon="Setting" @click="showColumnSetting = true">显示设置</el-button>
        </template>
      </div>
      <OrderItemsEmpty v-if="!tableData.length && !sourceOrder" :disabled="saving" @add="openProductPopup" />
      <div v-if="tableData.length && !sourceOrder" class="dispatch">
        <label>
          统一发货仓
          <el-select-v2 :model-value="uniformWarehouse" :options="warehouseOptions" filterable
            aria-label="批量选择仓库" :loading="choiceLoading" placeholder="为全部商品选择仓库"
            :disabled="saving" @change="applyWarehouseBatch" />
        </label>
        <span>也可以在每行单独选择仓库，修改数量或单价后自动重算金额。</span>
      </div>
      <el-alert v-if="choiceError" type="error" :closable="false" :title="choiceError">
        <el-button link @click="retrySalesChoices">重新加载客户和仓库</el-button>
        <el-button v-if="sourceOrder && !savedId" link @click="returnToSource">返回来源订单</el-button>
      </el-alert>
      <div v-if="tableData.length" class="table-wrapper">
        <el-table ref="lineTable" :data="tableData" max-height="480" style="width:100%" class="sale-lines">
          <el-table-column type="index" label="序号" class-name="sale-index" width="58" align="center" />
          <el-table-column label="商品" class-name="sale-product-cell" min-width="175">
            <template #default="{ row, $index }">
              <SalesField :message="lineErrors[$index]?.product">
                <strong class="product-name">{{ row.productName }}</strong>
                <small>{{ [visibleColumns.productCode && row.productCode, visibleColumns.spec && row.spec,
                  visibleColumns.attr && row.attr, visibleColumns.unit && row.unit].filter(Boolean).join(' · ') }}</small>
              </SalesField>
            </template>
          </el-table-column>
          <el-table-column label="发货仓库" class-name="sale-full sale-warehouse" min-width="168">
            <template #default="{ row, $index }">
              <SalesField :message="lineErrors[$index]?.warehouse">
                <span v-if="sourceOrder">{{ warehouseNames.get(row.warehouse) || '仓库不可用' }}</span>
                <el-select-v2 v-else v-model="row.warehouse" clearable filterable :options="warehouseOptions"
                  aria-label="销售仓库" placeholder="选择发货仓" :loading="choiceLoading" :disabled="saving" />
              </SalesField>
            </template>
          </el-table-column>
          <el-table-column v-if="tableData.some(r => r.batchEnabled || r.serialEnabled)" label="批次及序列号" class-name="sale-full" min-width="188">
            <template #default="{row, $index}">
              <template v-if="row.batchEnabled">
                <SalesField :message="lineErrors[$index]?.batch">
                  <el-input v-model="row.batch" :disabled="saving" placeholder="实际出库批次号" />
                </SalesField>
                <SalesField :message="lineErrors[$index]?.mfd">
                  <el-date-picker v-model="row.mfd" :disabled="saving" :automatic-dropdown="!lineErrors[$index]?.mfd"
                    value-format="YYYY-MM-DD" placeholder="生产日期" style="width:100%" />
                </SalesField>
              </template>
              <SalesField v-if="row.serialEnabled" :message="lineErrors[$index]?.serial">
                <el-input :disabled="saving" type="textarea" v-model="row.serialText" placeholder="每行一个序列号" />
              </SalesField>
            </template>
          </el-table-column>
          <el-table-column label="数量" class-name="sale-qty" :min-width="sourceOrder ? 144 : 122" align="center">
            <template #default="{ row, $index }">
              <SalesField :message="lineErrors[$index]?.quantity">
                <el-input-number v-model="row.quantity" :min="0" :max="row.available ?? 99999999.9999" :precision="4"
                  :disabled="saving" :controls="false" :aria-label="sourceOrder ? '本次开单数量' : '销售数量'"
                  @update:model-value="recalculate(row)" />
                <small v-if="sourceOrder">可开 {{ row.available }} {{ row.unit }}</small>
              </SalesField>
            </template>
          </el-table-column>
          <el-table-column label="单价（元）" class-name="sale-price" align="center" min-width="132">
            <template #default="{ row, $index }">
              <SalesField :message="lineErrors[$index]?.price">
                <span v-if="sourceOrder">{{ row.price }}</span>
                <el-input-number v-else v-model="row.price" :min="0" :max="99999999.9999" :precision="4"
                  :controls="false" :disabled="saving" aria-label="销售单价" @update:model-value="recalculate(row)" />
              </SalesField>
            </template>
          </el-table-column>
          <el-table-column v-if="sourceOrder" label="折扣率" class-name="sale-discount" align="center" width="78">
            <template #default="{row}">{{ row.discountPercent }}%</template>
          </el-table-column>
          <el-table-column v-if="visibleColumns.amount" prop="amount" label="未税金额" class-name="sale-amount" align="right" width="110" />
          <el-table-column label="税率 %" class-name="sale-tax" align="center" width="98">
            <template #default="{ row, $index }">
              <SalesField :message="lineErrors[$index]?.taxRate">
                <span v-if="sourceOrder">{{ row.taxRate }}%</span>
                <el-input-number v-else v-model="row.taxRate" :min="0" :max="100" :precision="2" :controls="false"
                  :disabled="saving" aria-label="税率" @update:model-value="recalculate(row)" />
              </SalesField>
            </template>
          </el-table-column>
          <el-table-column v-if="visibleColumns.taxAmount" prop="taxAmount" label="税额" class-name="sale-tax-amount" align="right" width="96" />
          <el-table-column label="价税合计" class-name="sale-total" align="right" min-width="117">
            <template #default="{row}"><strong>{{ Number(row.total).toFixed(4) }}</strong></template>
          </el-table-column>
          <el-table-column v-if="visibleColumns.remark" label="备注" class-name="sale-full" min-width="146">
            <template #default="{row}"><el-input v-model="row.remark" placeholder="行备注（可选）" /></template>
          </el-table-column>
          <el-table-column label="操作" class-name="sale-remove" width="72" align="center" fixed="right">
            <template #default="scope">
              <el-button link type="danger" :disabled="saving || (!!sourceOrder && tableData.length === 1)"
                @click="deleteRow(scope.$index)">移除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <!-- 列显隐弹窗（⚙按钮触发） -->
      <el-dialog v-model="showColumnSetting" title="列显示设置" width="360px">
        <el-checkbox-group v-model="checkedColumns">
          <el-checkbox v-for="(label, key) in columnLabels" :key="key" :value="key">
            {{ label }}
          </el-checkbox>
        </el-checkbox-group>
        <template #footer>
          <el-button @click="showColumnSetting = false">关闭</el-button>
        </template>
      </el-dialog>

      <!-- 税率批量设置 -->
      <el-dialog v-model="showTaxBatch" title="批量设置税率" width="320px">
        <el-input-number v-model="batchTax" :min="0" :max="100" :precision="2" aria-label="全部商品税率" />
        <template #footer>
          <el-button @click="showTaxBatch = false">取消</el-button>
          <el-button type="primary" @click="applyTaxBatch">保存</el-button>
        </template>
      </el-dialog>

      <OperationPopTable
        v-if="showProductPopup && !sourceOrder"
        sales
        @confirm="handleTableProductConfirm"
        @close="showProductPopup = false"
      />
    </div>

    <!-- 底部表单 -->
    <div v-show="tableData.length" ref="documentFormSectionRef" class="document-form-section">
      <h3>收款与其他信息 <small>暂未收款可填 0，审核后记入应收</small></h3>
      <DocumentForm :key="formRevision" ref="documentFormRef" :fields="salesOrderFields" :amount="documentNetAmount" :settlement-limit="Number(totalSum)" :amount-precision="4" :computed-amounts="true" :optional-fields="optionalFields" :disabled="posting" />
    </div>

    <footer v-if="tableData.length" class="sale-checkout">
      <div class="summary">
        <strong>{{ totalCount }} 行商品 · 价税合计 {{ totalSum }} 元</strong>
        <span role="status">下一步 · {{ nextStep }}</span>
      </div>
      <el-button v-if="!customerId && !sourceOrder" :disabled="choiceLoading || saving" @click="showCustomerDialog = true">选择客户</el-button>
      <el-button v-if="savedId && !changedSinceSave" type="primary" @click="openCurrentDraft">去核对销售单</el-button>
      <el-button v-else type="primary" :disabled="choiceLoading || !!choiceError || saving" :loading="saving" @click="handleSave">{{
        sourceOrder ? '保存草稿并去核对' : savedId ? '保存修改' : '保存草稿'
      }}</el-button>
    </footer>
  </div>
  <SalesOrderDetailDialog
    v-else
    :key="reviewId"
    visible
    :record="{ id: reviewId }"
    back-label="返回销售开单"
    @update:visible="closeReview"
  />
</template>

<script setup lang="ts">
import { useEntryDraft } from '@/composables/useEntryDraft'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { tradeDocumentDefaults } from '@/utils/tradeDocumentDefaults'
import DocumentForm from '@/components/documentform/DocumentForm.vue'
import OrderItemsEmpty from '@/components/workspace/OrderItemsEmpty.vue'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
import { defineAsyncComponent, ref, shallowRef, reactive, computed, onMounted, onDeactivated, nextTick, watch } from 'vue'
import { invalidateOptions } from '@/apis/optionCache'
import { onBeforeRouteLeave, useRouter } from 'vue-router'
import { ArrowDown, Plus, Setting } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { useCommonStore } from '@/stores/common'
import { useUserStore } from '@/stores/user'
import { requiredText, extractApiErrorMessage } from '@/utils/formValidation'

import { receivingAmounts } from '@/utils/receivingAmounts'
import { takeOrder } from '../orderCopy'
import SalesField from '../booking/SalesField.vue'
import { checkLine, focusSalesError, serialNumbers } from '../booking/salesFields'
import SalesCustomerPicker from '../SalesCustomerPicker.vue'
import { useSalesChoices } from '../salesChoices'

const {customers, warehouseOptions, frame:choiceFrame, load:loadChoices, loading:choiceLoading, error:choiceError}=useSalesChoices('sale')
import { saleOrderApi } from '@/apis/sales/order'
import type { SaleDTO } from '@/apis/sales/order/type'

// 客户选择对话框
const showCustomerDialog = ref(false)
// The handoff is consumed once. Keep the original order until its choices load or the user discards it.
const openDocument = useDocumentNavigation()
const SalesOrderDetailDialog = defineAsyncComponent(() => import('./SalesOrderDetailDialog.vue'))
const reviewId = ref('')
const sourceOrder = shallowRef<ReturnType<typeof takeOrder>>()
const formRevision = ref(0)
const customerId = ref('')

// 表头表单校验
const headerFormRef = ref<FormInstance>()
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

// 处理客户搜索
function handleCustomerSearch(params: any) {
  if (params && typeof params === 'object') {
    const name = params.name || params.customerName || ''
    headerForm.customer = name || ''
    customerId.value = String(params.customerId || params.id || '')
  }
  showCustomerDialog.value = false
  headerFormRef.value?.validateField('customer')
}

// 清除客户
function handleClearCustomer() {
  headerForm.customer = ''
  customerId.value = ''
}

// 总条数和总合计（状态栏数据）
const totalCount = computed(() => tableData.value.length)

const totalSum = computed(() => {
  return tableData.value
    .filter((r) => r.productName)
    .reduce((sum, r) => sum + Number(r.total || 0), 0)
    .toFixed(4)
})

type SalesLine = {
  source?: string; available?: number; discountPercent?: number;
  batchEnabled?: boolean; serialEnabled?: boolean; serialText?: string; batch?: string; mfd?: string;
  id?: string; goodsId?: string; productName: string; productCode: string; spec: string; attr: string;
  unit: string; warehouse: string; warehouseName?: string; price: number | string; quantity: number | string;
  amount: number | string; taxRate: number | string; taxAmount: number | string;
  total: number | string; remark: string
}
const tableData = ref<SalesLine[]>([])
const entry = ref<HTMLElement>()
const attempted = ref(false)
const warehouseNames = computed(() => new Map(warehouseOptions.value.map(w => [w.value, w.label])))
const lineIssues = computed(() => tableData.value.map(row =>
  checkLine(row, warehouseNames.value, sourceOrder.value ? 'linked' : 'direct')
))
const lineErrors = computed(() => attempted.value ? lineIssues.value : [])
watch(() => tableData.value.length, count => { if (!count) attempted.value = false })

// ====== 列显隐（设置⚙）======
const showColumnSetting = ref(false)
const columnLabels: Record<string,string> = {
  productCode: '商品编号', spec: '规格型号', attr: '辅助属性', unit: '单位',
  amount: '未税金额', taxAmount: '税额', remark: '备注信息'
}
const checkedColumns = ref(['productCode','spec','attr','unit'])
const visibleColumns = reactive<Record<string, boolean>>({})
watch(
  checkedColumns,
  (val) => {
    for (const k in columnLabels) visibleColumns[k] = val.includes(k)
  },
  { immediate: true }
)

const uniformWarehouse = computed(() => {
  const first = tableData.value[0]?.warehouse
  return first && tableData.value.every(row => row.warehouse === first) ? first : undefined
})
function applyWarehouseBatch(value: string) {
  if (sourceOrder.value || saving.value || !warehouseNames.value.has(value)) return
  tableData.value.forEach(row => { row.warehouse = value })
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
  const qty = parseFloat(row.quantity) || 0
  const rate = parseFloat(row.taxRate) || 0

  // 计算金额、税额、总计
  const {net,actual}=receivingAmounts(price,qty,row.discountPercent || 0,Math.min(100,rate))
  row.amount=net
  row.taxAmount=+(actual-net).toFixed(4)
  row.total=actual

}

// New lines keep their own product, unit, price and quantity, even when another row is being edited.
function handleTableProductConfirm(selected: any[]) {
  if (sourceOrder.value || saving.value || !selected.length) return
  const warehouse = uniformWarehouse.value
  const additions = selected.map((p): SalesLine => {
    const row: SalesLine = {
      goodsId: String(p.id || ''), productName: p.name, productCode: p.code || '',
      spec: p.model || '', attr: p.selectedAttr || '', unit: p.unit || '',
      warehouse: warehouse && warehouseNames.value.has(warehouse) ? warehouse : '', price: p.salePrice ?? p.sell ?? 0, quantity: p.quantity ?? 1,
      batchEnabled: Number(p.batch) === 1, serialEnabled: Number(p.serial) === 1,
      taxRate: 0, amount: 0, taxAmount: 0, total: 0, remark: ''
    }
    recalculate(row)
    return row
  })
  tableData.value.push(...additions)
  showProductPopup.value = false
  nextTick(() => lineTable.value?.scrollTo({top: Number.MAX_SAFE_INTEGER}))
}
const lineTable = ref<{ scrollTo: (options: ScrollToOptions) => void }>()
function openProductPopup() {
  if (!sourceOrder.value && !saving.value) showProductPopup.value = true
}
function deleteRow(index: number) {
  if (saving.value || (sourceOrder.value && tableData.value.length <= 1)) return
  tableData.value.splice(index, 1)
}
const missingStep = computed(() => {
  if (choiceLoading.value) return '正在加载客户和仓库…'
  if (choiceError.value) return '请先重新加载客户和仓库。'
  if (!headerForm.frame || headerForm.frame !== choiceFrame.value) return '请核对本单所属组织。'
  if (!customerId.value) return '商品已添加，请选择客户。'
  if (!headerForm.documentDate) return '请选择单据日期。'
  if (!tableData.value.length) return '点击“添加商品”，可一次选择多种商品。'
  const missing = lineIssues.value.filter(row => row.warehouse)
  if (missing.length && !sourceOrder.value) return '还有 ' + missing.length + ' 行需要选择发货仓库。'
  const invalid = lineIssues.value.findIndex(row => Object.keys(row).length)
  if (invalid >= 0) return '第 ' + (invalid + 1) + ' 行' + Object.values(lineIssues.value[invalid])[0] + '。'
  return ''
})
const draftSnapshot = ref('')
const currentInput = computed(() => JSON.stringify([headerForm, customerId.value, tableData.value, documentFormRef.value?.formdata]))
const changedSinceSave = computed(() => draftSnapshot.value !== currentInput.value)
const nextStep = computed(() => {
  if (savedId.value && !changedSinceSave.value) return '草稿已保存，核对并审核销售单后才会扣减库存。'
  return missingStep.value || '核实商品、数量和收款信息后保存草稿。审核销售单后才会扣库存。'
})
async function closeReview() {
  // Unmount the editor after it has confirmed a discard, before running the parent leave guard.
  reviewId.value = ''
  await nextTick()
  if (openDocument.embedded) await openDocument.back()
}
async function openCurrentDraft() {
  if (!savedId.value || changedSinceSave.value) return
  try {
    if (openDocument.inPlace) {
      reviewId.value = savedId.value
      await clearSale()
      return
    }
    const failure = await openDocument({
      path: '/sales-order-report',
      query: { sale: savedId.value, number: headerForm.documentNumber }
    })
    const destination = router.currentRoute.value
    if (!failure && destination.path === '/sales-order-report' && destination.query.sale === savedId.value) {
      await clearSale()
      return
    }
  } catch {
    // The server has already saved the draft. Keep it available for a second navigation attempt.
  }
  ElMessage.warning('销售单已保存，可重试“去核对销售单”或从销售单列表打开。')
}

const router = useRouter()

// 销售单需要的字段
const salesOrderFields = [
  'documentCost', // 单据金额
  'actualAmount', // 实际金额
  'receivedAmount', // 实收金额
  'documentFee', // 单据费用
  'settlementAccount', // 结算账户
  'relatedPerson', // 关联人员
  'logistics', // 物流信息
  'documentAttachment', // 单据附件
  'remarks' // 备注信息
]

// 头部表单数据
const headerForm = reactive({
  frame: '',
  customer: '',
  ...tradeDocumentDefaults('sale')
})

const headerFormRules: FormRules = {
  frame: [requiredText('请选择所属组织', 'change')],
  customer: [requiredText('请选择客户', 'change')],
  documentDate: [requiredText('请选择单据日期', 'change')],
  documentNumber: [requiredText('单据编号未生成，请重新开单', 'blur')]
}

const formatOrderDateTime = (dateString?: string) => {
  if (!dateString) return ''
  return dateString.includes('T') ? dateString : `${dateString}T00:00:00`
}

// 商品弹窗控制
const showProductPopup = ref(false)

const optionalFields = computed(() => [
  'relatedPerson', 'logistics',
  ...(Number(documentFormRef.value?.formdata.receivedAmount || 0) > 0 ? [] : ['settlementAccount'])
])
watch(documentFormRef, form => {
  if (!form) return
  form.formdata.documentFee ??= 0
  form.formdata.receivedAmount ??= 0
  form.formdata.actualAmount ??= Number(totalSum.value)
})
const documentNetAmount = computed(() => tableData.value.reduce((sum, row) => sum + Number(row.amount || 0), 0))
watch(totalSum, value => {
  const form = documentFormRef.value?.formdata
  if (form) form.actualAmount = Number(value)
})
const saving = ref(false)
const posting = ref(false)
const savedId = ref('')
const savedVersion = ref('')
/**
 * 保存前同步底部单据金额（避免只填了商品却未写入单据金额导致校验失败）
 */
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

/**
 * 保存按钮处理函数
 */
async function handleSave() {
  if (saving.value || choiceLoading.value || choiceError.value) return
  attempted.value = true
  saving.value = true
  try {
  const validHeader = await headerFormRef.value?.validate().catch(() => false)
  if (!validHeader) {
    await focusSalesError(entry.value)
    return
  }
  if (!customerId.value || !customers.value.some(c => c.id === customerId.value) || headerForm.frame !== choiceFrame.value) {
    ElMessage.warning('请先选择制单组织和该组织可用的客户')
    return
  }
  if (lineErrors.value.some(row => Object.keys(row).length)) {
    saving.value = false
    await focusSalesError(entry.value)
    return
  }
  attempted.value = false

  prepareDocumentFormBeforeSave()

  const documentResult = await documentFormRef.value?.validateAndFocus()
  if (!documentResult?.valid) {
    const firstInvalid = documentFormSectionRef.value?.querySelector('.el-form-item.is-error')
    firstInvalid?.scrollIntoView?.({ block: 'center' })
    ElMessage.warning(documentResult?.message || '请完善单据信息必填项')
    return
  }

  const documentFormData = documentFormRef.value?.formdata
  if (!documentFormData) {
    ElMessage.error('无法获取底部表单数据')
    return
  }

  if (!tableData.value.length) {
    ElMessage.warning('请至少添加一条商品数据')
    return
  }

  try {
    const files = documentFormData.documentAttachment || []
    if (files.some(file => !file.url || (file.status && file.status !== 'success'))) throw new Error('附件尚未上传成功，请重试或移除失败附件')
    const saleData: SaleDTO = {
      id: savedId.value || undefined, version: savedVersion.value || undefined,
      frame: headerForm.frame,
      source: sourceOrder.value?.id,
      customer: customerId.value,
      time: formatOrderDateTime(headerForm.documentDate),
      number: headerForm.documentNumber,
      total: Number(documentFormData.documentCost) || parseFloat(totalSum.value) || 0,
      actual: Number(documentFormData.actualAmount) || parseFloat(totalSum.value) || 0,
      money: Number(documentFormData.receivedAmount) || 0,
      cost: Number(documentFormData.documentFee) || 0,
      account: documentFormData.settlementAccount || '',
      people: documentFormData.relatedPerson || '',
      logistics:
        typeof documentFormData.logistics === 'string'
          ? documentFormData.logistics
          : documentFormData.logistics?.number || documentFormData.logistics?.name || '',
      file: JSON.stringify(files.map(file => ({ name: file.name, url: file.url }))),
      data: documentFormData.remarks || '',
      user: userStore.getUser?.id || userStore.getUser?.username || 'system',
      examine: false,
      check: false,
      nucleus: 0,
      cse: 0,
      invoice: 0,
      items: tableData.value.map((item) => ({
        id: item.id, pid: savedId.value || '',
        source: item.source,
        batch: item.batch?.trim(),
        mfd: item.mfd,
        serial: item.serialEnabled ? JSON.stringify(serialNumbers(item.serialText)) : undefined,
        discount: (10000-Math.round((item.discountPercent || 0)*100))/10000,
        goods: item.goodsId!,
        goodsName: item.productName,
        goodsCode: item.productCode,
        spec: item.spec,
        attr: item.attr,
        unit: item.unit,
        warehouse: item.warehouse,
        price: Number(item.price) || 0,
        nums: Number(item.quantity) || 0,
        total: Number(item.amount) || 0,
        tax: Math.round((Number(item.taxRate) || 0)*100) / 10000,
        tat: Number(item.taxAmount) || 0,
        tpt: Number(item.total) || 0,
        data: item.remark
      }))
    }

    posting.value = true
    const response = savedId.value ? await saleOrderApi.updateSale(saleData) : await saleOrderApi.addSale(saleData)

    if (response.code === 10000) {
      savedId.value = String(response.data?.id || savedId.value)
      savedVersion.value = response.data?.version || savedVersion.value
      tableData.value.forEach((row, index) => { row.id = response.data?.items?.[index]?.id })

      if (!savedId.value) {
        ElMessage.warning('未收到销售单编号，请先在销售单列表核实保存结果。')
        return
      }
      draftSnapshot.value = currentInput.value
      if ((sourceOrder.value || Number(response.data?.examine) === 1) && router.currentRoute.value.path === '/sales-order') {
        await openCurrentDraft()
      } else {
        ElMessage.success('销售单已保存，可在销售单列表继续核对。')
      }
    } else {
      ElMessage.error(response.message || '保存失败')
    }
  } catch (error) {
    console.error('保存失败:', error)
    ElMessage.error(extractApiErrorMessage(error, '保存失败，请重试'))
  }

  } finally { posting.value = saving.value = false }
}

// A copied order opens in a temporary workspace. Protect edits when using its Back button
// or a sidebar link, but let a user leave an untouched allocation without confirmation.
const sourceSnapshot = ref('')
if (openDocument.embedded) {
  onBeforeRouteLeave(async () => {
    if (saving.value) {
      ElMessage.warning('正在保存销售单，请稍后再返回')
      return false
    }
    if (reviewId.value || !tableData.value.length ||
        (savedId.value ? !changedSinceSave.value : currentInput.value === sourceSnapshot.value)) return true
    try {
      await ElMessageBox.confirm('离开后会丢失尚未保存的出库信息。', '离开销售单',
        { confirmButtonText: '放弃修改', cancelButtonText: '继续编辑' })
      return !saving.value
    } catch { return false }
  })
}

async function returnToSource() {
  const orderId = sourceOrder.value?.id
  if (!orderId || savedId.value || saving.value) return
  if (openDocument.embedded) return openDocument.back()
  if (tableData.value.length) {
    try {
      await ElMessageBox.confirm('返回后需重新配货，当前未保存的出库输入将清空。', '返回来源订单',
        { confirmButtonText: '返回订单', cancelButtonText: '继续编辑' })
    } catch { return }
  }
  const failed = await openDocument({ path: '/sales-booking', query: { orderId } })
  if (!failed && (openDocument.inPlace || router.currentRoute.value.query.orderId === orderId)) await clearSale()
}

async function startNewSale() {
  if(saving.value)return
  try {
    await ElMessageBox.confirm('已保存的草稿仍可在销售单列表查看，未保存的输入将清空。', '新开一单',
      {confirmButtonText:'新开一单',cancelButtonText:'继续编辑'})
  } catch { return }
  await clearSale()
  if (choiceError.value || !headerForm.frame) await retrySalesChoices()
}

async function clearSale() {
  sourceOrder.value=undefined
  savedId.value=savedVersion.value=''
  handleClearCustomer()
  Object.assign(headerForm,tradeDocumentDefaults('sale'))
  tableData.value=[]
  draftSnapshot.value = sourceSnapshot.value = ''
  formRevision.value++
  await nextTick()
  headerFormRef.value?.clearValidate()
}

async function retrySalesChoices() {
  invalidateOptions()
  await refreshSalesChoices()
}

async function refreshSalesChoices() {
  const incoming = takeOrder('sale', !!sourceOrder.value || !!savedId.value || !!headerForm.customer || tableData.value.length > 0)
  if (incoming) {
    sourceOrder.value = incoming
    invalidateOptions()
    showProductPopup.value = showCustomerDialog.value = false
  }
  const source = sourceOrder.value
  const frame = source?.frame || headerForm.frame
  if (!await loadChoices(frame) || source !== sourceOrder.value) return
  if (frame && choiceFrame.value !== frame) {
    choiceError.value = '单据所属组织已变化，请重新核实组织后再开单。'
    return
  }
  headerForm.frame = choiceFrame.value
  if (source) {
    const customer = customers.value.find(c => c.id === source.customer)
    if (!customer) {
      choiceError.value = '来源订单的客户在本组织不可用，请检查客户资料或开单权限。'
      return
    }
    const allocations = tableData.value.length ? tableData.value : source.items
    if (allocations.some(line => !warehouseNames.value.has(line.warehouse))) {
      choiceError.value = '原发货仓库已不可用，请重新加载或返回来源订单重新配货。'
      return
    }
    handleCustomerSearch(customer)
    // A revisit must not restore omitted items or overwrite quantities, batches and serial numbers.
    if (tableData.value.length) return
    const lines=source.items.map(item=>{
      const row:SalesLine={source:item.id, batchEnabled:item.plan.batch, serialEnabled:item.plan.serial, available:Number(item.available),discountPercent:Number(item.discount || 0),
        goodsId:item.goods,productCode:item.number,productName:item.name,unit:item.unit,
        attr:item.attr || '',spec:'',price:item.price,quantity:Number(item.available),taxRate:item.tax,warehouse:item.warehouse,
        remark:item.data || '',amount:0,taxAmount:0,total:0}
      recalculate(row)
      return row
    })
    tableData.value = lines
    await nextTick()
    if (source === sourceOrder.value && !savedId.value) sourceSnapshot.value = currentInput.value
    return
  }
  const current = customers.value.find(c => c.id === customerId.value)
  if (customerId.value && !current) handleClearCustomer()
  else if (current) headerForm.customer = current.name
  for (const row of tableData.value) {
    if (row.warehouse && !warehouseNames.value.has(row.warehouse)) row.warehouse = ''
  }
}
let restoredFrame = ''
watch(()=>headerForm.frame, (frame)=>{
  // The first frame is part of the restored form. refreshSalesChoices rechecks the
  // customer and every warehouse against that organization on mount.
  if (restoredFrame && frame === restoredFrame) {
    restoredFrame = ''
    return
  }
  if(frame!==choiceFrame.value){
    handleClearCustomer()
    void refreshSalesChoices()
  }
})
useEntryDraft('sales-order', !openDocument.embedded,
  () => sourceOrder.value || savedId.value || (!tableData.value.length && !customerId.value) ? null : ({
    rows: tableData.value, customer: customerId.value, name: headerForm.customer,
    frame: headerForm.frame, date: headerForm.documentDate, number: headerForm.documentNumber
  }),
  draft => {
    if (sourceOrder.value || savedId.value || tableData.value.length || !draft.number || draft.rows.length > 200) return false
    customerId.value = draft.customer
    headerForm.customer = draft.name
    restoredFrame = draft.frame
    headerForm.frame = draft.frame
    headerForm.documentDate = draft.date
    headerForm.documentNumber = draft.number
    tableData.value = draft.rows
    return true
  })

onMounted(loadOrgOptions)
onMounted(refreshSalesChoices)
onDeactivated(() => {
  reviewId.value = ''
  showProductPopup.value = false
  showCustomerDialog.value = false
  showColumnSetting.value = false
  showTaxBatch.value = false
})
usePageRevisit(()=>Promise.all([loadOrgOptions(),refreshSalesChoices()]))
</script>
<style scoped>
.page-container {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 14px;
  padding: 0;
  container-type: inline-size;
  color: var(--el-text-color-primary);
}
.table-section, .document-form-section, .sale-checkout {
  position: relative;
  min-width: 0;
  padding: 20px 24px;
  border-radius: 14px;
  background: var(--el-bg-color);
  border: 1px solid var(--psi-border);
  box-shadow: var(--psi-shadow);
}
.header-form {
  display: grid;
  grid-template-columns: 1fr 1.3fr 1fr minmax(276px, 1.55fr);
  gap: 16px;
  margin-top: 14px;
}
.header-form :deep(.el-form-item) { margin: 0; min-width: 0; }
.header-form :deep(.el-form-item__label) { margin: 0 0 6px; line-height: 20px; font-size: 13px; }
.header-form :deep(.el-date-editor), .header-form .el-select { width: 100%; min-width: 0; }
.header-form :deep(.el-input__wrapper), .header-form :deep(.el-select__wrapper) { min-height: 38px; }
.header-form .number-input :deep(.el-input__wrapper) { background: var(--el-fill-color-light); }
.items-title, .dispatch, .sale-checkout, .dispatch label {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}
.items-title { margin-bottom: 14px; }
.header-row { border-bottom: 1px solid var(--el-border-color-lighter); margin-bottom: 18px; padding-bottom: 20px; }
h3 { margin: 0 auto 0 0; font-size: 16px; line-height: 26px; }
h3 small { margin-left: 8px; font-weight: normal; }
.items-title .el-button, .sale-checkout .el-button { margin: 0; }
.dispatch { margin-bottom: 14px; background: var(--el-fill-color-light); padding: 12px 14px; border-radius: 9px; font-size: 13px; }
.dispatch .el-select-v2, .dispatch .el-select { width: 222px; max-width: 100%; }
.dispatch span, .summary span, small { color: var(--el-text-color-regular); font-size: 13px; line-height: 1.6; }
.sale-lines small { display: block; }
.table-wrapper { min-width: 0; overflow: hidden; }
.sale-lines :deep(.el-input-number) { width: 100%; }
.sale-lines :deep(.el-table__cell) { padding: 11px 0; }
.sale-lines :deep(th.el-table__cell) { color: var(--el-text-color-regular); background: var(--el-fill-color-light); }
.product-name { overflow-wrap: anywhere; font-weight: 600; }
.document-form-section { scroll-margin-top: 16px; }
.document-form-section :deep(.root-container), .document-form-section :deep(.form-section) {
  padding: 0; box-shadow: none; margin: 0; background: transparent;
}
.document-form-section h3 { margin-bottom: 16px; }
.sale-checkout { position: sticky; bottom: 8px; z-index: 5; padding-block: 14px; }
.summary { display: grid; margin-right: auto; gap: 3px; font-size: 15px; }
@container (max-width: 860px) {
  .header-form { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .document-form-section :deep(.el-col) { flex: 0 0 50%; max-width: 50%; }
}
@container (max-width: 580px) {
  .table-section, .document-form-section, .sale-checkout { padding: 14px; }
  .header-form { grid-template-columns: minmax(0,1fr); gap: 10px; }
  .summary { width: 100%; }
  .sale-checkout .el-button { flex: 1; }
  .document-form-section :deep(.el-col) { flex: 0 0 100%; max-width: 100%; }
  .document-form-section :deep(.el-row) { row-gap: 12px; }
}
@container (max-width:760px) {
  .sale-checkout { position: static; }
  .sale-lines :deep(.el-table__header-wrapper),
  .sale-lines :deep(.el-table__body colgroup),
  .sale-lines :deep(.is-horizontal),
  .sale-lines :deep(td.sale-index) { display: none !important; }
  .sale-lines :deep(.el-scrollbar__view),
  .sale-lines :deep(.el-table__body),
  .sale-lines :deep(tbody) { display: block; width: 100% !important; }
  .sale-lines :deep(.el-table__row) {
    display: grid;
    grid-template-columns: repeat(2,minmax(0,1fr));
    column-gap: 12px;
    margin-bottom: 10px;
    padding: 8px 10px;
    border: 1px solid var(--psi-border);
    border-radius: 10px;
  }
  .sale-lines :deep(td.el-table__cell) {
    position: static;
    display: block;
    border: 0;
    text-align: left;
    padding: 5px 0;
    background: transparent;
  }
  .sale-lines :deep(td .cell) { padding: 0; }
  .sale-lines :deep(.sale-product-cell) { grid-area: 1/1/2/3; padding-right: 56px !important; }
  .sale-lines :deep(td.sale-remove) { position: static !important; grid-area: 1/2; text-align: right; align-self: start; justify-self:end; width: 52px; }
  .sale-lines :deep(td.sale-remove::before) { display:none; }
  .sale-lines :deep(.sale-full) { grid-column: 1/-1; }
  .sale-lines :deep(td .cell::before) { display:block; font-size:12px; color:var(--el-text-color-regular); }
  .sale-lines :deep(.sale-qty .cell::before) { content:'数量'; }
  .sale-lines :deep(.sale-price .cell::before) { content:'单价（元）'; }
  .sale-lines :deep(.sale-tax .cell::before) { content:'税率 %'; }
  .sale-lines :deep(.sale-total .cell::before) { content:'价税合计（元）'; }
  .sale-lines :deep(.sale-amount .cell::before) { content:'未税金额'; }
  .sale-lines :deep(.sale-tax-amount .cell::before) { content:'税额'; }
  .sale-lines :deep(.sale-discount .cell::before) { content:'折扣率'; }
  .sale-lines :deep(.sale-warehouse .cell::before) { content:'发货仓库'; }
}
</style>
