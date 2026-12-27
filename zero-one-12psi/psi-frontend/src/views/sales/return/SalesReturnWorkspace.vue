<template>
  <section class="return-workspace" :class="{ 'show-editor': editorVisible }" aria-label="销售退货">
    <el-tabs v-show="!editorVisible" v-model="tab">
      <el-tab-pane label="按销售单退货" name="source">
        <form class="return-search" @submit.prevent="findSources">
          <label
            >销售单号<el-input
              v-model="sourceNumber"
              placeholder="输入销售单号"
              clearable
              aria-label="来源销售单编号"
              @clear="findSources"
          /></label>
          <label
            >客户<el-input
              v-model="sourceCustomer"
              placeholder="输入客户名称或编号"
              clearable
              aria-label="来源客户"
              @clear="findSources"
          /></label>
          <el-checkbox v-model="onlyAvailable" @change="findSources">仅看可退</el-checkbox>
          <el-button :icon="Search" type="primary" native-type="submit" :loading="sourceLoading"
            >查询销售单</el-button
          >
          <el-button :icon="RefreshLeft" @click="resetSources">重置</el-button>
          <el-button @click="openDocument('/sales-order-report', loadVisible)">查看销售单</el-button>
        </form>
        <el-alert v-if="sourceError" :title="sourceError" type="error" :closable="false"
          ><el-button @click="loadSources">重新查询销售单</el-button></el-alert
        >
        <div
          v-if="
            !sourceError &&
            !sourceLoading &&
            !sources.some((row) => row.returnState === 'available')
          "
          class="source-help"
        >
          <div>
            <strong
              ><el-icon><InfoFilled /></el-icon
              >{{
                sources.length ? '本页没有可直接退货的销售单' : '未找到符合条件的销售单'
              }}</strong
            >
            <small v-if="sources.some((row) => row.returnState === 'missing')">
              历史单据缺少出库凭据，请核实原始记录，勿重复开单。
            </small>
            <small v-else>可以调整筛选条件，或在退货单列表中查找已占用数量的草稿。</small>
            <small v-if="!sources.length">新销售单需核对并审核出库后才能办理退货。</small>
          </div>
          <el-button type="primary" plain @click="openDocument('/sales-order', loadVisible)"
            >去开销售单</el-button
          >
        </div>
        <details class="guide">
          <summary>分次退货时，可退数量怎么算？</summary>
          从原销售数量中扣除已退数量，以及其他退货草稿和已核对单占用的数量。
        </details>
        <el-table
          class="return-register source-register"
          :data="sources"
          v-loading="sourceLoading"
          empty-text="未找到可用的已审核销售单，请调整筛选或先完成销售出库"
        >
          <el-table-column label="销售单号 / 销售时间" min-width="222"
            ><template #default="{ row }"
              ><strong>{{ row.number }}</strong
              ><small>{{ row.timeText }}</small></template
            ></el-table-column
          >
          <el-table-column label="客户" min-width="156"
            ><template #default="{ row }">{{
              row.customerName || '客户资料待核实'
            }}</template></el-table-column
          >
          <el-table-column label="销售含税金额（元）" width="158" align="right"
            ><template #default="{ row }">{{ moneyText(row.actual) }}</template></el-table-column
          >
          <el-table-column label="退货情况" min-width="185"
            ><template #default="{ row }">
              <el-tag
                :type="
                  row.returnState === 'available'
                    ? 'success'
                    : row.returnState === 'missing'
                      ? 'warning'
                      : 'info'
                "
                >{{ sourceStates[row.returnState] || '待核实' }}</el-tag
              >
              <small v-if="row.returnState === 'missing'">请核实原单的出库记录</small>
              <small v-if="row.returnState === 'reserved'">请继续处理已有退货单</small>
            </template></el-table-column
          >
          <el-table-column label="操作" width="217" fixed="right"
            ><template #default="{ row }">
              <el-button
                v-if="row.returnState === 'available'"
                size="small"
                type="primary"
                :disabled="editorLoading || busy"
                @click="startSource(row.id)"
                >开退货单</el-button
              >
              <el-button
                v-if="row.returnCount"
                link
                type="primary"
                :disabled="busy"
                @click="showRelated(row)"
                >退货记录（{{ row.returnCount }}）</el-button
              >
              <el-button
                v-if="row.returnState !== 'available' && !row.returnCount"
                link
                type="primary"
                @click="viewSource(row.id, row.number)"
                >查看原销售单</el-button
              >
            </template></el-table-column
          >
        </el-table>
        <el-pagination
          layout="prev,pager,next,total"
          :pager-count="5"
          :current-page="sourcePage"
          :page-size="10"
          :total="sourceTotal"
          @current-change="changeSourcePage"
        />
      </el-tab-pane>
      <el-tab-pane label="退货单列表" name="saved">
        <form class="return-search" @submit.prevent="findSaved">
          <label
            >退货单号<el-input
              v-model="returnNumber"
              placeholder="输入退货单号"
              clearable
              aria-label="退货单查询编号"
              @clear="findSaved"
          /></label>
          <label
            >客户<el-input
              v-model="returnCustomer"
              placeholder="输入客户名称或编号"
              clearable
              aria-label="退货客户"
              @clear="findSaved"
          /></label>
          <label
            >处理状态<select v-model="stage" aria-label="退货状态" @change="findSaved">
              <option value="">全部状态</option>
              <option value="draft">待核对</option>
              <option value="checked">待审核</option>
              <option value="posted">已入账</option>
            </select></label
          >
          <el-button :icon="Search" type="primary" native-type="submit" :loading="savedLoading"
            >查询退货单</el-button
          >
          <el-button :icon="RefreshLeft" @click="resetSaved">重置</el-button>
          <el-button @click="chooseSource">新建退货单</el-button>
        </form>
        <el-tag v-if="related" closable class="related" @close="clearRelated"
          >原销售单 {{ related.number }}</el-tag
        >
        <div v-if="selectedSaved.length" class="batch">
          已选 {{ selectedSaved.length }} 张
          <el-button v-if="allDrafts" :disabled="blockBatch" @click="reviewSelected(1)"
            >核对选中</el-button
          >
          <el-button v-if="allChecked" :disabled="blockBatch" @click="reviewSelected(0)"
            >反核对选中</el-button
          >
          <el-button
            v-if="allChecked"
            type="success"
            :disabled="blockBatch"
            @click="postSelected(1)"
            >审核选中</el-button
          >
          <el-button
            v-if="allApproved"
            type="warning"
            :disabled="blockBatch"
            @click="postSelected(0)"
            >反审核选中</el-button
          >
          <span v-if="!allDrafts && !allChecked && !allApproved"
            >请勾选相同状态的退货单进行批量操作。</span
          >
        </div>
        <el-alert v-if="savedError" :title="savedError" type="error" :closable="false"
          ><el-button @click="loadSaved">重新查询退货单</el-button></el-alert
        >
        <el-table
          class="return-register saved-register"
          :data="savedRows"
          row-key="id"
          v-loading="savedLoading"
          empty-text="没有符合条件的退货单，可切换到“按销售单退货”"
          @selection-change="selectedSaved = $event"
        >
          <el-table-column type="selection" width="44" />
          <el-table-column label="退货单号 / 退货时间" min-width="213"
            ><template #default="{ row }"
              ><strong>{{ row.number }}</strong
              ><small>{{ row.timeText }}</small></template
            ></el-table-column
          >
          <el-table-column label="客户 / 原销售单" min-width="204"
            ><template #default="{ row }"
              >{{ row.customerName || '客户资料待核实'
              }}<small>{{ row.sourceNumber || '来源待核实' }}</small></template
            ></el-table-column
          >
          <el-table-column label="退货金额（元）" width="137" align="right"
            ><template #default="{ row }">{{ moneyText(row.actual) }}</template></el-table-column
          >
          <el-table-column label="退款 / 冲减应收（元）" width="178" align="right"
            ><template #default="{ row }">
              {{ Number(row.examine) === 1 ? '已退' : '计划退' }} {{ moneyText(row.money)
              }}<small>冲减 {{ moneyText(Number(row.actual) - Number(row.money)) }}</small>
            </template></el-table-column
          >
          <el-table-column label="处理状态" width="104"
            ><template #default="{ row }">
              <el-tag
                :type="
                  Number(row.examine) === 1
                    ? 'success'
                    : Number(row.check) === 1
                      ? 'warning'
                      : 'info'
                "
                >{{
                  Number(row.examine) === 1
                    ? '已入账'
                    : Number(row.check) === 1
                      ? '待审核'
                      : '待核对'
                }}</el-tag
              >
            </template></el-table-column
          >
          <el-table-column label="操作" width="174" fixed="right"
            ><template #default="{ row }">
              <el-button
                type="primary"
                size="small"
                :disabled="busy || editorLoading"
                @click="openReturn(row.id)"
                >{{
                  Number(row.examine) === 1
                    ? '查看入账'
                    : Number(row.check) === 1
                      ? '去审核'
                      : '编辑 / 核对'
                }}</el-button
              >
              <el-button
                v-if="isDraft(row) && !Number(row.nucleus)"
                link
                type="danger"
                :disabled="busy || editorLoading"
                @click="removeRow(row)"
                >删除</el-button
              >
            </template></el-table-column
          >
        </el-table>
        <el-pagination
          layout="prev,pager,next,total"
          :pager-count="5"
          :current-page="savedPage"
          :page-size="10"
          :total="savedTotal"
          @current-change="changeSavedPage"
        />
      </el-tab-pane>
    </el-tabs>
    <el-alert v-if="entryError && !editorVisible" :title="entryError" type="error" :closable="false" />

    <DocumentPanel
      v-if="editorVisible"
      class="sales-return-panel"
      :title="savedId ? '销售退货单详情' : '新建销售退货单'"
      :back="openDocument.embedded ? '返回原单' : tab === 'saved' ? '返回退货单列表' : '返回销售单列表'"
      :busy="busy"
      managed
      hide-close
      @close="closeEditor"
    >
      <div class="source-caption">
        <el-tag :type="approved ? 'success' : checked ? 'warning' : 'info'">{{
          statusLabel
        }}</el-tag
        ><strong>{{ customerLabel }}</strong>
        <span>来源销售单 {{ sourceLabel }}</span>
        <span v-if="sourceTime">{{ sourceTime }}</span>
        <el-button
          link
          type="primary"
          :disabled="busy || editorLoading"
          @click="viewSource(sourceId, sourceLabel)"
          >查看原销售单</el-button
        >
      </div>
      <el-alert v-if="editorError" :title="editorError" type="error" :closable="false" show-icon>
        <el-button v-if="savedId" :disabled="busy || editorLoading" @click="reloadDraft"
          >重新读取草稿</el-button
        >
      </el-alert>
      <div v-loading="editorLoading">
        <div class="goods-heading">
          <h3>退回商品</h3>
          <template v-if="!readOnly">
            <span>可退数已扣除其他退货单占用量</span>
            <el-button
              :disabled="busy || editorLoading || rows.length > 200"
              @click="selectAll(true)"
              >全部退回</el-button
            >
            <el-button :disabled="busy || editorLoading" @click="selectAll(false)"
              >清空选择</el-button
            >
          </template>
        </div>
        <el-table :data="rows" row-key="source" border max-height="320" class="return-items">
          <el-table-column v-if="!readOnly" label="退货" width="56" align="center"
            ><template #default="{ row }">
              <el-checkbox
                v-model="row.selected"
                @change="toggleLine(row)"
                :disabled="busy || editorLoading"
                :aria-label="`退货 ${row.goodsName}`"
              /> </template
          ></el-table-column>
          <el-table-column label="商品 / 原出库仓库" min-width="194"
            ><template #default="{ row }">
              <strong>{{ row.goodsName }}</strong>
              <small>{{
                [row.goodsNumber, row.attr, row.batch].filter(Boolean).join(' · ')
              }}</small>
              <small>{{ row.warehouseName || '无仓库信息' }} · {{ row.unit }}</small>
            </template></el-table-column
          >
          <el-table-column v-if="!readOnly" label="原销 / 已退 / 占用" width="150" align="center"
            ><template #default="{ row }"
              >{{ row.sourceQuantity ?? row.nums }} / {{ row.returned || 0 }} /
              {{ row.reserved || 0 }}</template
            ></el-table-column
          >
          <el-table-column v-if="!readOnly" label="本次可退" width="112" align="right"
            ><template #default="{ row }"
              ><strong>{{ row.available }}</strong></template
            ></el-table-column
          >
          <el-table-column label="本次退货数量" width="158"
            ><template #default="{ row }">
              <span v-if="readOnly">{{ row.quantity }}</span>
              <el-input
                v-else
                v-model.number="row.quantity"
                type="number"
                min="0"
                :max="row.available"
                step="0.0001"
                :disabled="busy || editorLoading"
                placeholder="输入数量"
                @input="row.selected = true"
                :aria-label="`退货数量 ${row.goodsName}`"
              /> </template
          ></el-table-column>
          <el-table-column label="原单价（元）" width="130" align="right"
            ><template #default="{ row }">{{ moneyText(row.price) }}</template></el-table-column
          >
          <el-table-column label="退货含税金额（元）" align="right" width="162"
            ><template #default="{ row }">{{
              row.selected ? moneyText(estimate(row)) : '—'
            }}</template></el-table-column
          >
        </el-table>
        <section
          v-if="
            rows.some((row) => row.selected && (row.serialRequired || row.serialSelection.length))
          "
          aria-label="退回原销售序列号"
        >
          <h3>选择退回的原销售序列号</h3>
          <div
            v-for="row in rows.filter(
              (item) => item.selected && (item.serialRequired || item.serialSelection.length)
            )"
            :key="row.source"
          >
            <p>
              {{ row.goodsName }} · 已选 {{ row.serialSelection.length }} 个<span
                v-if="!readOnly && serialCount(row) !== null"
                >，当前退货数量需要 {{ serialCount(row) }} 个</span
              >
            </p>
            <el-select
              v-model="row.serialSelection"
              multiple
              filterable
              :disabled="busy || readOnly || editorLoading"
              :aria-label="`退货序列号 ${row.goodsName}`"
              placeholder="选择实际退回的原销售序列号"
              style="width: 100%"
              ><el-option
                v-for="number in readOnly ? row.serialSelection : row.availableSerials || []"
                :key="number"
                :label="number"
                :value="number"
            /></el-select>
            <p v-if="!readOnly && serialCount(row) === null" role="alert">
              当前退货数量不能换算为整数个序列号，请先调整数量。
            </p>
          </div>
        </section>
        <h3>退款与冲减应收</h3>
        <el-form
          label-position="top"
          :disabled="busy || readOnly || editorLoading"
          class="draft-fields"
        >
          <el-form-item :label="approved ? '已入账退款（元）' : '本次退款（元）'">
            <el-input
              v-model.number="form.money"
              type="number"
              min="0"
              step="0.0001"
              aria-label="计划退款金额"
            />
          </el-form-item>
          <el-form-item
            class="account"
            :label="
              readOnly
                ? '退款账户'
                : form.money > 0
                  ? '退款账户（必选）'
                  : '退款账户（无退款无需选择）'
            "
          >
            <el-select
              v-model="form.account"
              filterable
              remote
              clearable
              :disabled="Number(form.money) <= 0"
              :remote-method="searchAccounts"
              :loading="accountLoading"
              placeholder="按账户名称或编号搜索"
              aria-label="退款账户"
              ><el-option
                v-for="account in accounts"
                :key="account.id"
                :value="account.id"
                :label="`${account.name} ${account.number || ''}`"
            /></el-select>
          </el-form-item>
          <el-form-item label="单据费用（另计）"
            ><el-input
              v-model.number="form.cost"
              type="number"
              min="0"
              step="0.0001"
              aria-label="单据费用"
          /></el-form-item>
        </el-form>
        <div v-if="!readOnly" class="money-actions">
          <el-button :disabled="busy || editorLoading" @click="creditOnly">只冲减应收</el-button>
          <el-button
            :disabled="busy || editorLoading || Number(estimatedTotal) <= 0"
            @click="form.money = Number(estimatedTotal)"
            >全额退款</el-button
          >
          <span>部分退款时直接填写金额，剩余部分自动冲减客户应收。</span>
        </div>
        <el-alert
          v-if="accountError && form.money > 0"
          :title="accountError"
          type="error"
          :closable="false"
        />
        <el-form
          label-position="top"
          :disabled="busy || readOnly || editorLoading"
          class="metadata"
        >
          <el-form-item label="退货单编号" required
            ><el-input readonly :title="form.number" :model-value="form.number" maxlength="32" aria-label="退货单编号"
          /></el-form-item>
          <el-form-item label="退货时间" required
            ><el-date-picker
              v-model="form.time"
              type="datetime"
              value-format="YYYY-MM-DD HH:mm:ss"
              placeholder="选择退货日期"
              style="width: 100%"
          /></el-form-item>
          <el-form-item label="退货备注"
            ><el-input
              v-model="form.data"
              maxlength="256"
              aria-label="退货备注"
              placeholder="退货原因或其他说明（选填）"
          /></el-form-item>
        </el-form>
      </div>
      <template #actions>
        <div class="summary">
          <span
            >{{ readOnly ? '退货含税合计' : '选中明细预计含税合计' }}：<strong>{{
              estimatedTotal
            }}</strong>
            元</span
          >
          <span
            >{{ approved ? '已退' : '计划退款' }}
            <strong>{{ moneyText(form.money) }}</strong> 元</span
          >
          <span
            >冲减应收 <strong>{{ creditText }}</strong> 元</span
          >
        </div>
        <div class="controls">
          <div role="status" :class="{ warning: !!issue }">{{ issue || nextStep }}</div>
          <el-button :type="approved ? 'primary' : 'default'" :disabled="busy" @click="closeEditor()">关闭</el-button>
          <el-button
            v-if="!savedId || (!approved && !checked)"
            :type="!savedId || dirty ? 'primary' : 'default'"
            :loading="busy"
            :disabled="readOnly || editorLoading || !!issue || (!!savedId && (!version || !dirty))"
            @click="save"
            >{{ savedId ? '保存草稿修改' : '保存退货草稿' }}</el-button
          >
          <el-button
            v-if="savedId && !approved"
            :type="checked || dirty ? 'default' : 'primary'"
            :disabled="busy || editorLoading || !version || dirty"
            @click="reviewCurrent"
            >{{ checked ? '反核对退货单' : '核对退货单' }}</el-button
          >
          <el-button
            v-if="savedId && (checked || approved)"
            :type="approved ? 'warning' : 'primary'"
            :link="approved"
            :disabled="busy || editorLoading || !version"
            @click="postCurrent"
            >{{ approved ? '反审核退货单' : '审核并入账' }}</el-button
          >
        </div>
      </template>
    </DocumentPanel>
  </section>
</template>

<script setup lang="ts">
import { generateBillNumber } from '@/utils/billNumber'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { useTabMemory } from '@/composables/useTabMemory'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { InfoFilled, Search, RefreshLeft } from '@element-plus/icons-vue'
import { saleOrderApi } from '@/apis/sales/order'
import { returnDraftApi } from '@/apis/sales/returnDraft'
import type { ReturnDraftInput } from '@/apis/sales/returnDraft'
import { extractApiErrorMessage } from '@/utils/formValidation'

const route = useRoute()
const router = useRouter()
const openDocument = useDocumentNavigation()
const tab = ref(
  route.name === 'SalesReturnReport' || typeof route.query.draft === 'string' ? 'saved' : 'source'
)
const sourceNumber = ref(''),
  sourceCustomer = ref(''),
  sourcePage = ref(1),
  sourceTotal = ref(0),
  sources = ref<Record<string, any>[]>([]),
  sourceLoading = ref(false),
  sourceError = ref('')
const returnNumber = ref(''),
  returnCustomer = ref(''),
  savedPage = ref(1),
  savedTotal = ref(0),
  savedRows = ref<Record<string, any>[]>([]),
  savedLoading = ref(false),
  savedError = ref('')
const entryError = ref(''),
  editorError = ref(''),
  editorVisible = ref(false),
  editorLoading = ref(false),
  busy = ref(false)
const savedId = ref(''),
  version = ref(''),
  sourceId = ref(''),
  sourceVersion = ref(''),
  sourceLabel = ref(''),
  customerLabel = ref(''),
  readOnly = ref(false)
const rows = ref<Record<string, any>[]>([]),
  accounts = ref<Record<string, any>[]>([]),
  accountLoading = ref(false),
  accountError = ref('')
const selectedSaved = ref<Record<string, any>[]>([]),
  checked = ref(false),
  approved = ref(false),
  savedSnapshot = ref('')
const form = reactive({ number: '', time: '', money: 0, cost: 0, account: '', data: '' })
let sourceSequence = 0,
  savedSequence = 0,
  editorSequence = 0,
  accountSequence = 0
const sourceStates: Record<string, string> = {
  available: '有可退商品',
  missing: '缺少出库凭据',
  empty: '缺少销售明细',
  reserved: '剩余数量已占用',
  finished: '已退完'
}
const sourceTime = ref(''),
  onlyAvailable = ref(false),
  stage = ref('')
const related = ref<{ id: string; number: string }>()
const ownerPath = route.path
const filters = reactive({
  tab,
  sourceNumber,
  sourceCustomer,
  onlyAvailable,
  sourcePage,
  returnNumber,
  returnCustomer,
  stage,
  savedPage,
  related
})
const memory = useTabMemory<{
  filters?: typeof filters
  editor?: { source: string; draft: string }
  input?: ReturnType<typeof captureInput>
}>(() => ({}))
if (memory.filters) Object.assign(filters, memory.filters)
if (route.query.draft) tab.value = 'saved'
else if (route.query.source) tab.value = 'source'

function captureInput() {
  return {
    source: sourceId.value,
    sourceVersion: sourceVersion.value,
    draft: savedId.value,
    version: version.value,
    form: { ...form },
    lines: rows.value.map((row) => ({
      source: row.source,
      quantity: row.quantity,
      selected: row.selected,
      serialSelection: [...row.serialSelection] as string[]
    }))
  }
}

// 先读取最新单据和可选明细。仅合并同一版本的用户输入，不复用单价、库存或审核状态。
function restoreInput() {
  const input = memory.input
  if (!input) return
  delete memory.input
  if (
    readOnly.value ||
    input.source !== sourceId.value ||
    input.draft !== savedId.value ||
    input.sourceVersion !== sourceVersion.value ||
    input.version !== version.value
  ) {
    ElMessage.warning('单据状态或版本已变化，已显示最新内容，请重新核对。')
    return
  }
  const live = new Map(rows.value.map((row) => [row.source, row]))
  for (const line of input.lines) {
    if (!line.selected) continue
    const row = live.get(line.source)
    if (
      !row ||
      Number(line.quantity) > Number(row.available) ||
      line.serialSelection.some((serial) => !row.availableSerials?.includes(serial))
    ) {
      ElMessage.warning('可退数量或序列号已变化，请按最新明细重新填写。')
      return
    }
  }
  for (const line of input.lines) {
    const row = live.get(line.source)
    if (row) Object.assign(row, line)
  }
  const sameAccount = input.form.account === form.account
  Object.assign(form, input.form, { account: sameAccount ? form.account : '' })
  ElMessage.info(
    !sameAccount && form.money > 0
      ? '已恢复未保存的填写内容，请重新选择退款账户。'
      : '已恢复未保存的填写内容，请核对后保存。'
  )
}

const isDraft = (r: Record<string, any>) => Number(r.examine) === 0 && Number(r.check) === 0
const allDrafts = computed(() => selectedSaved.value.every(isDraft))
const allChecked = computed(() =>
  selectedSaved.value.every((r) => Number(r.examine) === 0 && Number(r.check) === 1)
)
const allApproved = computed(() => selectedSaved.value.every((r) => Number(r.examine) === 1))
const blockBatch = computed(() => busy.value || savedLoading.value || editorLoading.value)
function changeSourcePage(page: number) {
  if (sourcePage.value === page || tab.value !== 'source') return
  sourcePage.value = page
  void loadSources()
}
function changeSavedPage(page: number) {
  if (savedPage.value === page || tab.value !== 'saved') return
  savedPage.value = page
  void loadSaved()
}
function chooseSource() {
  tab.value = 'source'
}
function clearRelated() {
  related.value = undefined
  findSaved()
}
function creditOnly() {
  form.money = 0
  form.account = ''
}
function findSources() {
  sourcePage.value = 1
  void loadSources()
}
function resetSources() {
  sourceNumber.value = ''
  sourceCustomer.value = ''
  onlyAvailable.value = false
  findSources()
}
function findSaved() {
  savedPage.value = 1
  void loadSaved()
}
function clearSavedFilters() {
  related.value = undefined
  returnNumber.value = ''
  returnCustomer.value = ''
  stage.value = ''
  savedPage.value = 1
}
function resetSaved() {
  clearSavedFilters()
  void loadSaved()
}
function showRelated(row: Record<string, any>) {
  clearSavedFilters()
  related.value = { id: row.id, number: row.number }
  tab.value = 'saved'
}
function toggleLine(row: Record<string, any>) {
  if (row.selected) row.quantity = Math.min(1, Number(row.available))
  else {
    row.quantity = ''
    row.serialSelection = []
  }
}
function selectAll(selected: boolean) {
  if (readOnly.value || busy.value) return
  for (const row of rows.value) {
    row.selected = selected
    if (selected) row.quantity = row.available
    else toggleLine(row)
  }
}
function chinaTime(date: Date) {
  return new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23'
  }).format(date)
}
const moneyText = (value: unknown) =>
  Number.isFinite(Number(value)) ? Number(value).toFixed(4) : '—'
function estimate(row: Record<string, any>) {
  if (readOnly.value || (row.id && Number(row.quantity) === Number(row.nums)))
    return Number(row.tpt || 0)
  const original = Number(row.sourceQuantity ?? row.nums),
    quantity = Number(row.quantity)
  if (!Number.isFinite(quantity) || quantity <= 0 || quantity > 99999999.9999 || !(original > 0))
    return 0
  // Match the service's separate net and tax rounding. The last partial return gets the residue.
  const scaled = (n: number) => BigInt(Math.round(n * 10000))
  const base = scaled(original)
  if (!base) return 0
  function prorate(value: number, remaining?: number) {
    const share = Number((scaled(value) * scaled(quantity) + base / BigInt(2)) / base) / 10000
    if (remaining == null) return share
    return quantity === Number(row.available)
      ? Number(remaining)
      : Math.min(share, Number(remaining))
  }
  if (row.originalNet == null) return prorate(Number(row.tpt || 0))
  return prorate(row.originalNet, row.remainingNet) + prorate(row.originalTax, row.remainingTax)
}
const estimatedTotal = computed(() => {
  if (savedId.value && !dirty.value && persistedAmount.value != null)
    return moneyText(persistedAmount.value)
  return (
    rows.value.filter((r) => r.selected).reduce((n, r) => n + Math.round(estimate(r) * 10000), 0) /
    10000
  ).toFixed(4)
})
const persistedAmount = ref<number>()
const creditText = computed(() =>
  Number(form.money) >= 0 && Number(form.money) <= Number(estimatedTotal.value)
    ? moneyText(Number(estimatedTotal.value) - Number(form.money))
    : '—'
)
const statusLabel = computed(() =>
  approved.value
    ? '已入账'
    : checked.value
      ? '已核对 · 待审核'
      : !savedId.value
        ? '新建'
        : dirty.value
          ? '修改未保存'
          : '已保存 · 待核对'
)
const nextStep = computed(() => {
  if (editorLoading.value) return '正在核实来源和退货数量…'
  if (savedId.value && !version.value) return '请重新读取草稿，核实最新状态。'
  if (approved.value) return '退货已入库并入账，可以关闭。'
  if (checked.value) return '确认商品和退款账户后审核入账。要修改请先反核对。'
  if (!savedId.value) return '保存仅占用可退数量，不改变库存或资金。'
  if (dirty.value) return '请先保存未提交的修改，再核对退货单。'
  return '确认商品和退款金额后点击“核对退货单”，审核后才入账。'
})
function validAmount(value: unknown) {
  return (
    value !== '' &&
    value != null &&
    Number.isFinite(Number(value)) &&
    Number(value) >= 0 &&
    Number(value) < 1e12 &&
    Number(Number(value).toFixed(4)) === Number(value)
  )
}
const issue = computed(() => {
  if (readOnly.value || editorLoading.value || (savedId.value && !dirty.value)) return ''
  if (!form.number.trim() || !form.time) return '请填写退货单编号和退货时间。'
  if (sourceTime.value && form.time < sourceTime.value)
    return '退货时间不能早于原销售时间 ' + sourceTime.value
  const selected = rows.value.filter((r) => r.selected)
  if (!selected.length || selected.length > 200) return '请勾选 1 到 200 行实际退回的商品。'
  for (const r of selected) {
    if (!validAmount(r.quantity) || !Number(r.quantity))
      return r.goodsName + ' 的退货数量大于零才可保存，最多 4 位小数。'
    if (Number(r.quantity) > Number(r.available))
      return r.goodsName + ' 本次最多可退 ' + r.available + ' ' + r.unit
    if (
      r.serialRequired &&
      (serialCount(r) === null ||
        serialCount(r) !== r.serialSelection.length ||
        new Set(r.serialSelection).size !== r.serialSelection.length ||
        r.serialSelection.some((n: string) => !r.availableSerials?.includes(n)))
    )
      return '请按退货基础数量选择可用的原销售序列号'
  }
  if (!validAmount(form.money) || !validAmount(form.cost))
    return '退款金额和费用须为非负数，最多 4 位小数。'
  if (Number(form.money) > Number(estimatedTotal.value)) return '退款不能超过本次退货含税金额。'
  if (Number(form.money) > 0 && !form.account) return '有实际退款，请选择退款账户。'
  return ''
})
async function allowDiscard() {
  if (!dirty.value || readOnly.value) return true
  try {
    await ElMessageBox.confirm('退货单还有未保存的修改，离开后会丢失。', '放弃本次修改？', {
      confirmButtonText: '放弃修改',
      cancelButtonText: '继续编辑'
    })
    return true
  } catch {
    return false
  }
}
async function closeEditor() {
  if (busy.value || !(await allowDiscard())) return
  editorSequence++
  accountSequence++
  editorLoading.value = false
  editorVisible.value = false
  delete memory.input
  if (await openDocument.back()) return
  if (route.query.draft || route.query.source) {
    const query = { ...route.query }
    delete query.draft
    delete query.source
    delete query.sourceVersion
    await router.replace({ path: ownerPath, query })
  }
}
async function reloadDraft() {
  if (!busy.value && !editorLoading.value && (await allowDiscard())) await openReturn(savedId.value)
}
async function viewSource(sale: string, number: string) {
  if (busy.value || editorLoading.value) return
  try {
    // The embedded sale can resume an existing form. A link from the list has no form yet.
    const resume = openDocument.inPlace && editorVisible.value
    await openDocument({
      path: '/sales-order-report',
      query: { sale, number, ...(resume ? { resumeReturn: '1' } : {}) },
      state: {
        fromReturn: route.fullPath,
        resumeReturn: editorVisible.value && (!!savedId.value || dirty.value)
      }
    }, editorVisible.value ? undefined : loadVisible)
  } catch (error) {
    ElMessage.error(extractApiErrorMessage(error))
  }
}
function serialSelection(raw: any): string[] {
  const values = typeof raw === 'string' ? JSON.parse(raw || '[]') : raw || []
  if (!Array.isArray(values)) throw new Error('序列号记录格式不正确，请先核对原单据')
  return values.map((value) => (typeof value === 'string' ? value : String(value.number || '')))
}
function serialCount(row: Record<string, any>): number | null {
  const count = (Number(row.quantity) * Number(row.serialBaseQuantity)) / Number(row.sourceQuantity)
  return Number.isFinite(count) && count > 0 && Math.abs(count - Math.round(count)) < 0.00000001
    ? Math.round(count)
    : null
}
function editorSnapshot() {
  return JSON.stringify({
    form,
    rows: rows.value.map((row) => ({
      id: row.id,
      source: row.source,
      quantity: row.quantity,
      selected: row.selected,
      serial: row.serialSelection,
      data: row.data
    }))
  })
}
const dirty = computed(() => !!savedSnapshot.value && editorSnapshot() !== savedSnapshot.value)
async function loadSources() {
  const sequence = ++sourceSequence
  sourceLoading.value = true
  sourceError.value = ''
  try {
    const result = await returnDraftApi.sources({
      pageIndex: sourcePage.value,
      pageSize: 10,
      number: sourceNumber.value.trim() || undefined,
      customer: sourceCustomer.value.trim() || undefined,
      onlyAvailable: onlyAvailable.value
    })
    if (sequence !== sourceSequence) return
    const last = Math.max(1, Math.ceil(Number(result.total) / 10))
    if (sourcePage.value > last) {
      sourcePage.value = last
      await loadSources()
      return
    }
    sources.value = result.rows || []
    sourceTotal.value = Number(result.total)
  } catch (error) {
    if (sequence === sourceSequence) {
      sources.value = []
      sourceTotal.value = 0
      sourceError.value = extractApiErrorMessage(error)
    }
  } finally {
    if (sequence === sourceSequence) sourceLoading.value = false
  }
}
async function loadSaved() {
  const sequence = ++savedSequence
  savedLoading.value = true
  savedError.value = ''
  try {
    const result = await returnDraftApi.list({
      pageIndex: savedPage.value,
      pageSize: 10,
      source: related.value?.id,
      examine: stage.value ? Number(stage.value === 'posted') : undefined,
      check: stage.value === 'draft' ? 0 : stage.value === 'checked' ? 1 : undefined,
      id: returnNumber.value.trim() || undefined,
      customer: returnCustomer.value.trim() || undefined
    })
    if (sequence !== savedSequence) return
    selectedSaved.value = []
    const last = Math.max(1, Math.ceil(Number(result.total) / 10))
    if (savedPage.value > last) {
      savedPage.value = last
      await loadSaved()
      return
    }
    savedRows.value = result.rows || []
    savedTotal.value = Number(result.total)
  } catch (error) {
    if (sequence === savedSequence) {
      savedRows.value = []
      savedTotal.value = 0
      savedError.value = extractApiErrorMessage(error)
    }
  } finally {
    if (sequence === savedSequence) savedLoading.value = false
  }
}
async function startSource(id: string, expectedVersion?: string) {
  accountSequence++
  accountLoading.value = false
  const sequence = ++editorSequence
  editorLoading.value = true
  entryError.value = ''
  try {
    const [document, result] = await Promise.all([
      saleOrderApi.getDocument(id),
      saleOrderApi.getGenerateReturnData(id)
    ])
    if (sequence !== editorSequence) return
    if (document.code !== 10000 || result.code !== 10000 || !result.data || !document.data)
      throw new Error(result.message || document.message || '来源销售单读取失败')
    const preview = result.data
    if (
      preview.source !== id ||
      preview.sourceVersion !== document.data.version ||
      (expectedVersion && expectedVersion !== preview.sourceVersion)
    )
      throw new Error('来源销售单已变化，请重新查询并核对后选择')
    savedId.value = ''
    version.value = ''
    sourceId.value = id
    sourceVersion.value = preview.sourceVersion
    sourceLabel.value = preview.sourceNumber
    customerLabel.value = document.data.header.customerName || preview.customer
    const header = document.data.header as Record<string, any>
    sourceTime.value =
      header.timeEpoch != null
        ? chinaTime(new Date(Number(header.timeEpoch)))
        : String(header.time || '')
            .slice(0, 19)
            .replace('T', ' ')
    persistedAmount.value = undefined
    rows.value = preview.items.map((item) => ({
      ...item,
      serialSelection: [],
      selected: preview.items.length === 1,
      quantity: preview.items.length === 1 ? Math.min(1, Number(item.available)) : ''
    }))
    Object.assign(form, {
      number: generateBillNumber('XSTHD'),
      time: chinaTime(new Date()),
      money: 0,
      cost: 0,
      account: '',
      data: ''
    })
    accounts.value = []
    editorError.value = ''
    accountError.value = ''
    readOnly.value = false
    checked.value = false
    approved.value = false
    savedSnapshot.value = editorSnapshot()
    restoreInput()
    editorVisible.value = true
    void searchAccounts('')
  } catch (error) {
    if (sequence === editorSequence) entryError.value = extractApiErrorMessage(error)
  } finally {
    if (sequence === editorSequence) editorLoading.value = false
  }
}
async function openReturn(id: string) {
  accountSequence++
  accountLoading.value = false
  const sequence = ++editorSequence
  editorLoading.value = true
  entryError.value = ''
  try {
    const document = await returnDraftApi.document(id)
    if (sequence !== editorSequence) return
    const head = document.header
    savedId.value = id
    version.value = document.version
    sourceId.value = String(head.source)
    sourceVersion.value = document.sourceVersion
    sourceLabel.value = head.sourceNumber || String(head.source)
    customerLabel.value = head.customerName || String(head.customer)
    sourceTime.value = head.sourceTimeText || ''
    persistedAmount.value = head.actual == null ? undefined : Number(head.actual)
    rows.value = document.items.map((item) => ({
      ...item,
      serialSelection: serialSelection(item.serial),
      selected: true,
      quantity: Number(item.nums)
    }))
    Object.assign(form, {
      number: head.number,
      time: head.timeText,
      money: Number(head.money),
      cost: Number(head.cost || 0),
      account: head.account || '',
      data: head.data || ''
    })
    accounts.value = head.account
      ? [{ id: String(head.account), name: head.accountName || String(head.account) }]
      : []
    readOnly.value =
      Number(head.examine) !== 0 || Number(head.check) !== 0 || Number(head.nucleus) !== 0
    checked.value = Number(head.check) === 1
    approved.value = Number(head.examine) !== 0
    savedSnapshot.value = editorSnapshot()
    editorError.value = ''
    accountError.value = ''
    editorVisible.value = true
    if (!readOnly.value) {
      let options: Awaited<ReturnType<typeof returnDraftApi.sourceOptions>>
      try {
        options = await returnDraftApi.sourceOptions(id)
      } catch (error) {
        if (sequence === editorSequence) {
          readOnly.value = true
          editorError.value = '编辑来源选项读取失败：' + extractApiErrorMessage(error)
        }
        return
      }
      if (sequence !== editorSequence) return
      if (
        options.version !== document.version ||
        options.sourceVersion !== document.sourceVersion ||
        rows.value.some((row) => !options.items.some((item) => item.source === row.source))
      ) {
        version.value = ''
        readOnly.value = true
        throw new Error('退货单或来源已变化，请重新读取草稿后核对')
      }
      const existing = new Map(rows.value.map((row) => [row.source, row]))
      rows.value = options.items.map((item) => {
        const previous = existing.get(item.source)
        if (!previous)
          return {
            ...item,
            id: undefined,
            serialSelection: [],
            selected: false,
            quantity: ''
          }
        return { ...item, ...previous, available: item.available ?? previous.nums }
      })
      savedSnapshot.value = editorSnapshot()
      void searchAccounts('')
    }
    restoreInput()
  } catch (error) {
    if (sequence === editorSequence) {
      const message = extractApiErrorMessage(error)
      if (editorVisible.value) {
        version.value = ''
        readOnly.value = true
        editorError.value = message
      } else entryError.value = message
    }
  } finally {
    if (sequence === editorSequence) editorLoading.value = false
  }
}
async function searchAccounts(keyword: string) {
  if (!sourceId.value) return
  const sequence = ++accountSequence
  accountLoading.value = true
  accountError.value = ''
  try {
    const result = await returnDraftApi.accounts(sourceId.value, keyword, !!savedId.value)
    if (sequence === accountSequence) {
      const current = accounts.value.filter((item) => item.id === form.account)
      accounts.value = [
        ...current,
        ...result.filter((item) => !current.some((existing) => existing.id === item.id))
      ]
    }
  } catch (error) {
    if (sequence === accountSequence) accountError.value = extractApiErrorMessage(error)
  } finally {
    if (sequence === accountSequence) accountLoading.value = false
  }
}
async function save() {
  if (
    busy.value ||
    editorLoading.value ||
    readOnly.value ||
    issue.value ||
    (savedId.value && (!version.value || !dirty.value))
  )
    return
  editorError.value = ''
  const selected = rows.value.filter((row) => row.selected)
  const input: ReturnDraftInput = {
    id: savedId.value || undefined,
    version: version.value || undefined,
    source: sourceId.value,
    sourceVersion: sourceVersion.value,
    number: form.number.trim(),
    time: form.time,
    money: Number(form.money || 0),
    cost: Number(form.cost || 0),
    account: Number(form.money) > 0 ? form.account : '',
    data: form.data,
    salesReturnOrderInfos: selected.map((row) => ({
      id: savedId.value ? row.id : undefined,
      source: row.source,
      nums: Number(row.quantity),
      serial: JSON.stringify(row.serialSelection),
      data: row.data || ''
    }))
  }
  busy.value = true
  try {
    const id = await returnDraftApi.save(input)
    savedId.value = id
    version.value = ''
    if (!input.id) {
      clearSavedFilters()
      returnNumber.value = input.number
      tab.value = 'saved'
    }
    await openReturn(id)
    if (!version.value)
      editorError.value =
        '草稿已保存，详情读取失败：' + (editorError.value || '请重新读取草稿；不要重复新增')
    else ElMessage.success('退货草稿已保存，未入库或退款')
    await loadVisible()
    if (version.value && !editorError.value && route.query.draft !== id)
      await router.replace({ path: ownerPath, query: { draft: id } })
  } catch (error) {
    editorError.value = extractApiErrorMessage(error)
  } finally {
    busy.value = false
  }
}
async function removeRow(row: Record<string, any>) {
  if (busy.value) return
  const id = String(row.id),
    reviewed = String(row.version || '')
  const sequence = savedSequence
  try {
    await ElMessageBox.confirm(
      `删除未核对的退货草稿【${row.number}】及明细？已核对、审核或存在关联记录的单据会被拒绝。`,
      '删除退货草稿',
      { type: 'warning' }
    )
  } catch {
    return
  }
  if (busy.value || sequence !== savedSequence) return
  busy.value = true
  try {
    await returnDraftApi.remove(id, reviewed)
    if (savedRows.value.length === 1 && savedPage.value > 1) savedPage.value--
    await loadVisible()
    ElMessage.success('退货草稿已删除，可退数量已释放')
  } catch (error) {
    savedError.value = extractApiErrorMessage(error)
  } finally {
    busy.value = false
  }
}
async function reviewCurrent() {
  if (busy.value || editorLoading.value || !savedId.value || !version.value || approved.value)
    return
  if (dirty.value) {
    editorError.value = '请先保存未提交的修改，再重新核对退货单'
    return
  }
  const id = savedId.value,
    reviewed = version.value,
    target = checked.value ? 0 : 1
  try {
    await ElMessageBox.confirm(
      target
        ? '核对当前显示版本的退货单？这不会入库或退款。'
        : '反核对后可继续修改草稿，不会变更库存或资金。',
      '核对销售退货单',
      { type: 'warning' }
    )
  } catch {
    return
  }
  if (busy.value || !editorVisible.value || id !== savedId.value || reviewed !== version.value)
    return
  if (dirty.value) {
    editorError.value = '确认期间内容已变化，请先保存后重新核对'
    return
  }
  busy.value = true
  try {
    await returnDraftApi.review([id], target, reviewed)
    version.value = ''
    await openReturn(id)
    await loadVisible()
    if (!version.value) return
    ElMessage.success(target ? '退货单已核对，未入库或退款' : '退货单已反核对')
  } catch (error) {
    editorError.value = extractApiErrorMessage(error)
  } finally {
    busy.value = false
  }
}
async function reviewSelected(target: 0 | 1) {
  if (
    blockBatch.value ||
    !selectedSaved.value.length ||
    !(target ? allDrafts.value : allChecked.value)
  )
    return
  const selection = [...selectedSaved.value],
    ids = selection.map((row) => String(row.id)),
    versions = Object.fromEntries(
      selection.map((row) => [String(row.id), String(row.version || '')])
    )
  if (selection.some((row) => !/^[0-9a-f]{64}$/.test(String(row.version || '')))) {
    savedError.value = '选中单据缺少版本，请刷新列表后重新选择'
    return
  }
  const sequence = savedSequence,
    selectionKey = JSON.stringify(selection.map((row) => [row.id, row.version]))
  try {
    await ElMessageBox.confirm(
      `将${target ? '核对' : '反核对'}选中的${ids.length}张退货单，任一版本变化则整批取消；不会入库或退款。`,
      '批量核对退货单',
      { type: 'warning' }
    )
  } catch {
    return
  }
  if (
    busy.value ||
    savedLoading.value ||
    sequence !== savedSequence ||
    JSON.stringify(selectedSaved.value.map((row) => [row.id, row.version])) !== selectionKey
  )
    return
  busy.value = true
  try {
    await returnDraftApi.review(ids, target, versions)
    await loadVisible()
    ElMessage.success('选中退货单核对状态已处理，未入库或退款')
  } catch (error) {
    savedError.value = extractApiErrorMessage(error)
  } finally {
    busy.value = false
  }
}
async function postCurrent() {
  if (
    busy.value ||
    editorLoading.value ||
    !savedId.value ||
    !version.value ||
    (!checked.value && !approved.value)
  )
    return
  if (dirty.value) {
    editorError.value = '请先保存修改并重新核对，再审核退货单'
    return
  }
  const id = savedId.value,
    reviewed = version.value,
    target = approved.value ? 0 : 1
  const summary =
    '退货单 ' +
    form.number +
    '，含税 ' +
    estimatedTotal.value +
    ' 元，退款 ' +
    moneyText(form.money) +
    ' 元' +
    (form.money > 0
      ? '（' + (accounts.value.find((a) => a.id === form.account)?.name || '请核实退款账户') + '）'
      : '') +
    '，冲减客户应收 ' +
    creditText.value +
    ' 元。'
  try {
    await ElMessageBox.confirm(
      summary +
        (target
          ? '确认按原出库凭据退回库存并入账？'
          : '确认撤销本次库存、退款和应收记录？有后续使用或核销时将拒绝撤销。'),
      target ? '确认退货入账' : '确认退货反审核',
      {
        type: 'warning',
        confirmButtonText: target ? '确认入账' : '确认反审核',
        cancelButtonText: '取消'
      }
    )
  } catch {
    return
  }
  if (
    busy.value ||
    !editorVisible.value ||
    id !== savedId.value ||
    reviewed !== version.value ||
    dirty.value
  )
    return
  busy.value = true
  try {
    await returnDraftApi.post([id], target, reviewed)
    version.value = ''
    await openReturn(id)
    await loadVisible()
    if (!version.value) return
    ElMessage.success(target ? '销售退货已审核入账' : '销售退货已反审核，仍为已核对状态')
  } catch (error) {
    editorError.value = extractApiErrorMessage(error)
  } finally {
    busy.value = false
  }
}
async function postSelected(target: 0 | 1) {
  if (
    blockBatch.value ||
    !selectedSaved.value.length ||
    !(target ? allChecked.value : allApproved.value)
  )
    return
  const selection = [...selectedSaved.value],
    ids = selection.map((row) => String(row.id)),
    versions = Object.fromEntries(
      selection.map((row) => [String(row.id), String(row.version || '')])
    )
  if (selection.some((row) => !/^[0-9a-f]{64}$/.test(String(row.version || '')))) {
    savedError.value = '选中单据缺少版本，请刷新列表后重新选择'
    return
  }
  const sequence = savedSequence,
    key = JSON.stringify(selection.map((row) => [row.id, row.version]))
  const refunds = selection.reduce((n, r) => n + Number(r.money), 0),
    gross = selection.reduce((n, r) => n + Number(r.actual), 0)
  try {
    await ElMessageBox.confirm(
      `将${target ? '审核入账' : '反审核'}选中的 ${ids.length} 张退货单，合计退款 ${moneyText(refunds)} 元，冲减应收 ${moneyText(gross - refunds)} 元。任意单据版本、状态、库存或账户校验失败，整批不处理。请确认已核对全部选中单据。`,
      '批量退货入账操作',
      { type: 'warning' }
    )
  } catch {
    return
  }
  if (
    busy.value ||
    savedLoading.value ||
    sequence !== savedSequence ||
    key !== JSON.stringify(selectedSaved.value.map((row) => [row.id, row.version]))
  )
    return
  busy.value = true
  try {
    await returnDraftApi.post(ids, target, versions)
    await loadVisible()
    ElMessage.success('选中退货单入账状态已处理')
  } catch (error) {
    savedError.value = extractApiErrorMessage(error)
  } finally {
    busy.value = false
  }
}
function loadVisible() {
  return tab.value === 'saved' ? loadSaved() : loadSources()
}
watch(tab, () => {
  sourceSequence++
  savedSequence++
  selectedSaved.value = []
  entryError.value = ''
  if (!busy.value) void loadVisible()
})

function followTarget() {
  const { draft, source, sourceVersion: expectedVersion } = route.query
  const previous = memory.editor
  delete memory.editor
  if (typeof draft === 'string' && draft) {
    if (editorVisible.value && savedId.value === draft) return
    tab.value = 'saved'
    void openReturn(draft)
  } else if (typeof source === 'string' && source) {
    tab.value = 'source'
    void startSource(source, typeof expectedVersion === 'string' ? expectedVersion : undefined)
  } else if (previous?.draft) {
    void openReturn(previous.draft)
  } else if (previous?.source) {
    void startSource(previous.source)
  }
}

// 保存成功写入定位链接时留在当前编辑器。请求处理中，避免浏览器返回后把结果写到另一页。
const removeGuard = router.beforeEach((to, from) => {
  if (from.path !== ownerPath || to.name === 'Login' || to.name === 'Forbidden') return
  if (to.path === ownerPath && savedId.value && to.query.draft === savedId.value) return
  if (busy.value) {
    ElMessage.warning('正在处理退货单，请稍候再切换页面。')
    return false
  }
  // An embedded editor loses its private form memory when its parent closes.
  if ((to.path === ownerPath || openDocument.embedded) && editorVisible.value) return allowDiscard()
})
onBeforeUnmount(removeGuard)

watch(
  () => route.fullPath,
  () => {
    if (route.path !== ownerPath) return
    if (route.query.draft && route.query.draft === savedId.value && editorVisible.value) return
    editorSequence++
    accountSequence++
    editorLoading.value = false
    editorVisible.value = false
    entryError.value = ''
    followTarget()
  }
)
onMounted(() => {
  void loadVisible()
  followTarget()
})
onBeforeUnmount(() => {
  memory.filters = { ...filters }
  if (editorVisible.value && !busy.value && !editorLoading.value) {
    memory.editor = { source: sourceId.value, draft: savedId.value }
    if (!readOnly.value && dirty.value) memory.input = captureInput()
  }
  sourceSequence++
  savedSequence++
  editorSequence++
  accountSequence++
})
</script>

<style scoped>
.return-workspace {
  container: return-page / inline-size;
  padding: 10px 22px 20px;
  background: var(--el-bg-color);
  border-radius: 14px;
  border: 1px solid var(--psi-border);
  box-shadow: var(--psi-shadow);
  color: var(--el-text-color-primary);
}
.return-workspace.show-editor {
  padding: 0;
  background: transparent;
  box-shadow: none;
  border: 0;
}
.return-search,
.source-caption,
.money-actions,
.goods-heading,
.batch,
.controls,
.summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 14px;
  line-height: 1.6;
}
.source-help {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  background: #f1f8f7;
  border: 1px solid #deecea;
  margin-bottom: 12px;
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 14px;
  line-height: 1.8;
}
.return-search {
  align-items: flex-end;
  gap: 12px;
  margin: 4px 0 14px;
}
.return-search > label:not(.el-checkbox) {
  display: grid;
  gap: 5px;
  width: min(225px, 100%);
  font-size: 13px;
}
.return-search select {
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color);
  color: var(--el-text-color-regular);
  height: 36px;
  border-radius: 8px;
  padding: 0 8px;
  font: inherit;
}
.return-search .el-button,
.controls .el-button,
.money-actions .el-button,
.goods-heading .el-button,
.batch .el-button {
  margin: 0;
}
.guide,
.money-actions,
.goods-heading span,
small {
  font-size: 13px;
  line-height: 1.6;
  color: var(--el-text-color-regular);
}
.guide {
  color: var(--psi-muted);
  margin: 0 0 14px;
}
small {
  display: block;
  overflow-wrap: anywhere;
}
.related,
.batch,
.source-caption {
  margin-bottom: 12px;
}
.source-caption .el-button {
  margin-left: auto;
}
.source-caption {
  overflow-wrap: anywhere;
}
.batch,
.summary {
  padding: 10px 14px;
  background: var(--el-color-primary-light-9);
  border-radius: 6px;
}
.summary, .controls {
  flex: 1 1 100%;
}
.summary {
  justify-content: space-between;
  gap: 8px;
}
.summary strong {
  font-size: 17px;
  font-variant-numeric: tabular-nums;
}
.controls [role='status'] {
  text-align: left;
  flex: 1 1 300px;
  font-size: 13px;
}
.warning {
  color: var(--el-color-danger);
}
h3 {
  font-size: 15px;
  margin: 14px 0;
}
.goods-heading {
  margin-bottom: 9px;
}
.goods-heading h3 {
  margin: 4px 0;
}
.goods-heading span {
  margin-right: auto;
}
.draft-fields,
.metadata {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr) minmax(0, 1fr);
  gap: 0 16px;
}
.metadata {
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1.4fr);
  margin-top: 14px;
}
.money-actions {
  margin-top: -5px;
}
.el-pagination {
  margin-top: 0;
  overflow: auto;
}
@media (max-width: 820px) {
  .return-workspace {
    padding: 12px;
  }
}
@container return-page (max-width: 820px) {
  .draft-fields,
  .metadata {
    grid-template-columns: minmax(0, 1fr);
  }
}

.guide summary {
  cursor: pointer;
  color: var(--psi-muted);
}
.guide summary:hover {
  color: var(--psi-accent);
}
.source-help strong {
  font-weight: 600;
  color: #3b5760;
}
.source-help small {
  color: #506a73;
}
.source-help .el-icon {
  color: var(--psi-accent);
  margin-right: 7px;
  vertical-align: middle;
}
.return-workspace :deep(.el-tabs__nav-wrap:after) {
  height: 1px;
}
.return-workspace :deep(.el-tabs__item) {
  font-size: 15px;
  height: 46px;
}
.return-workspace :deep(.el-tabs__item.is-active) {
  font-weight: 600;
}
.return-search > .el-button,
.return-search > .el-checkbox {
  min-height: 36px;
}
.return-search > label {
  font-weight: 500;
}
.return-search .el-checkbox {
  margin-right: 4px;
}
.return-register {
  border-radius: 10px;
  border: 1px solid var(--psi-border);
  font-variant-numeric: tabular-nums;
}
.return-register strong {
  font-weight: 600;
  color: var(--psi-ink);
}
.return-register small {
  color: var(--psi-muted);
  font-size: 12px;
  margin-top: 3px;
}
.return-register :deep(.el-table__cell .cell) {
  padding-inline: 16px;
}
.return-register :deep(.el-table__cell.is-right) {
  font-weight: 550;
}
.return-register :deep(.el-table__cell .el-button--small) {
  min-height: 28px;
  padding-inline: 10px;
}
.return-register :deep(.el-table__inner-wrapper:before) {
  height: 0;
}
.return-register :deep(tbody tr:last-child td) {
  border-bottom: 0;
}
.return-register .el-tag {
  border: 0;
  font-weight: 500;
}
.return-register .el-tag--warning {
  color: #935512;
  background: #fff1d9;
}

@container return-page (max-width:750px) {
  .return-search {
    gap: 10px;
  }
  .return-search > label:not(.el-checkbox) {
    width: calc(50% - 5px);
  }
  .return-search .el-checkbox {
    margin: 0;
    flex-basis: 100%;
    min-height: 26px;
    height: 26px;
  }
  .return-search > .el-button {
    flex: 1;
    margin: 0;
    min-width: 0;
    font-size: 12px;
    padding: 0 5px;
  }
  .return-search > .el-button .el-icon {
    display: none;
  }
  .source-register :deep(td:nth-child(4) small) {
    display: none;
  }
  .return-search > label:has(select) {
    width: 100%;
  }
  .source-help {
    gap: 6px;
    padding: 12px;
  }
  .source-help small {
    font-size: 12px;
  }
  .source-help .el-button {
    min-height: 32px;
  }
  .guide {
    font-size: 12px;
  }
  .return-register {
    border: 0;
  }
  .return-register :deep(.el-scrollbar__view),
  .return-register :deep(.el-table__body),
  .return-register :deep(.el-table__header) {
    width: 100% !important;
    min-width: 0 !important;
  }
  .return-register :deep(colgroup),
  .return-register :deep(.el-scrollbar__bar.is-horizontal),
  .return-register :deep(.el-table__fixed-right-patch),
  .return-register :deep(.el-table-fixed-column--right:before) {
    display: none;
  }
  .source-register :deep(.el-table__header-wrapper),
  .saved-register :deep(th:not(.el-table-column--selection)) {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .saved-register :deep(.el-table__header th.el-table-column--selection) {
    background: white;
    border-bottom: 0;
    text-align: left;
  }
  .saved-register :deep(th.el-table-column--selection .cell:after) {
    content: '全选本页';
    margin-left: 8px;
  }
  .return-register :deep(.el-table__row) {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 10px 6px;
    border: 1px solid var(--psi-border);
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 12px;
    background: white;
  }
  .return-register :deep(.el-table__row td.el-table__cell) {
    display: block;
    position: static !important;
    width: auto !important;
    min-width: 0;
    border: 0;
    padding: 0;
    background: transparent !important;
    text-align: left;
  }
  .return-register :deep(td.el-table__cell .cell) {
    padding: 0;
    line-height: 20px;
    overflow-wrap: anywhere;
  }
  .return-register :deep(td .cell:before) {
    display: block;
    color: var(--psi-muted);
    font-size: 12px;
  }
  .return-register :deep(td:last-child) {
    grid-column: 1/-1;
  }
  .return-register :deep(td:last-child .cell) {
    border-top: 1px solid var(--psi-border);
    padding-top: 10px;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 8px;
    flex-wrap: wrap;
  }
  .return-register :deep(td .el-button) {
    min-height: 32px;
  }
  .source-register :deep(td:nth-child(4)) {
    grid-column: 2;
    grid-row: 1;
  }
  .source-register :deep(td:nth-child(2) .cell:before) {
    content: '客户';
  }
  .source-register :deep(td:nth-child(3) .cell:before) {
    content: '销售含税金额（元）';
  }
  .source-register :deep(td:nth-child(3) .cell) {
    text-align: right;
  }
  .source-register :deep(td:nth-child(4) .cell) {
    text-align: right;
    max-width: 118px;
  }
  .saved-register :deep(td:first-child) {
    grid-column: 2;
    grid-row: 1;
    justify-self: end;
  }
  .saved-register :deep(td:nth-child(6)) {
    grid-column: 2;
    grid-row: 2;
    justify-self: end;
  }
  .saved-register :deep(td:nth-child(3)) {
    grid-column: 1;
  }
  .saved-register :deep(td:nth-child(3) .cell:before) {
    content: '客户 / 原销售单';
  }
  .saved-register :deep(td:nth-child(4) .cell:before) {
    content: '退货金额（元）';
  }
  .saved-register :deep(td:nth-child(5) .cell) {
    text-align: right;
  }
  .saved-register :deep(td:nth-child(5) .cell:before) {
    content: '退款 / 冲减（元）';
  }
}
</style>
