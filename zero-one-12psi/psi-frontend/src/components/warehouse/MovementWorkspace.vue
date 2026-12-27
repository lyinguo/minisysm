<template>
  <section class="movement-workspace" ref="entry">
    <header>
      <el-tag :type="posted ? 'success' : 'info'">{{ status }}</el-tag>
      <span class="step">{{ nextStep }}</span>
      <el-button v-if="id || dirty" :disabled="busy" @click="newDocument">新建</el-button>
    </header>
    <el-alert v-if="error" type="error" :title="error" :closable="false" />
    <el-button v-if="retryId" type="primary" :loading="busy" @click="refreshDetail">重新加载单据</el-button>
    <div class="layout">
      <main v-if="!retryId">
        <el-form :disabled="busy || posted" label-position="top" class="head-form">
          <el-form-item label="单据编号"
            ><el-input readonly :title="header.number" :model-value="header.number" aria-label="单据编号" maxlength="32"
          /></el-form-item>
          <el-form-item label="业务时间" required :class="{ invalid: attempted && !header.time }"
            ><input
              v-model="header.time"
              type="datetime-local"
              aria-label="业务时间"
              step="1"
              :disabled="busy || posted"
            />
            <small v-if="attempted && !header.time">请选择业务时间</small>
          </el-form-item>
          <el-form-item label="备注"
            ><el-input v-model="header.data" aria-label="备注"
          /></el-form-item>
        </el-form>
        <div v-if="!posted" class="picker-row">
          <el-button :disabled="busy" :type="items.length ? 'default' : 'primary'" @click="picker = true">选择商品</el-button>
          <span v-if="items.length" class="hint">{{ items.length }} 行商品 · {{ counting ? '按现场数量填写，没货填 0' : '按基本单位填写要移到新仓库的数量' }}</span>
        </div>
        <div v-if="items.length" class="table-scroll">
          <table>
            <thead>
              <tr>
                <th>商品 / 属性 / 基本单位</th>
                <th>{{ counting ? '盘点仓库' : '调出仓库' }}</th>
                <th v-if="!counting">调入仓库</th>
                <th v-if="counting">账面数量</th>
                <th>{{ counting ? '实盘数量' : '调拨数量' }}</th>
                <th v-if="counting">差异</th>
                <th>{{ costLabel }}</th>
                <th v-if="hasTracking">批次 / 序列号</th>
                <th v-if="!posted">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in items" :key="row.id || index">
                <td class="product">
                  <strong>{{ index + 1 }}. {{ row.name }}</strong>
                  <div>{{ row.number }} {{ row.attr }} · {{ row.unit }}</div>
                </td>
                <td :data-label="counting ? '盘点仓库' : '调出仓库'" :class="{ invalid: issues[index]?.warehouse }">
                  <el-select-v2
                    v-model="row.warehouse"
                    aria-label="调出或盘点仓库"
                    :disabled="busy || posted || (counting && !!row.id)"
                    filterable
                    :options="warehouseOptions"
                  />
                  <small v-if="issues[index]?.warehouse">{{ issues[index].warehouse }}</small>
                </td>
                <td v-if="!counting" data-label="调入仓库" :class="{ invalid: issues[index]?.storehouse }">
                  <el-select-v2
                    v-model="row.storehouse"
                    aria-label="调入仓库"
                    :disabled="busy || posted"
                    filterable
                    :options="warehouseOptions"
                  />
                  <small v-if="issues[index]?.storehouse">{{ issues[index].storehouse }}</small>
                </td>
                <td v-if="counting" data-label="账面数量">{{ row.book_qty == null ? '保存时读取' : row.book_qty }}</td>
                <td :data-label="counting ? '实盘数量' : '调拨数量'" :class="{ invalid: issues[index]?.quantity }">
                  <input
                    v-model.number="row[counting ? 'counted' : 'nums']"
                    type="number"
                    :aria-label="counting ? '实盘数量' : '调拨数量'"
                    :min="counting ? 0 : 0.0001"
                    step="0.0001"
                    :disabled="busy || posted"
                  />
                  <small v-if="issues[index]?.quantity">{{ issues[index].quantity }}</small>
                </td>
                <td v-if="counting" data-label="差异">
                  {{
                    row.book_qty == null || row.counted == null || row.counted === ''
                      ? '—'
                      : Number((Number(row.counted) - Number(row.book_qty)).toFixed(4))
                  }}
                </td>
                <td :data-label="costLabel" :class="{ invalid: issues[index]?.price }">
                  <span v-if="posted && !counting">{{ row.actualPrice ?? '待核对' }}</span
                  ><input
                    v-else
                    v-model.number="row.price"
                    type="number"
                    aria-label="单位成本"
                    min="0"
                    step="0.0001"
                    :disabled="busy || posted"
                  />
                  <small v-if="issues[index]?.price">{{ issues[index].price }}</small>
                </td>
                <td v-if="hasTracking" data-label="批次 / 序列号">
                  <template v-if="row.batchEnabled">
                    <div :class="{ invalid: issues[index]?.batch }">
                      <el-input v-model="row.batch" placeholder="批次号" aria-label="批次号" maxlength="64"
                        :disabled="busy || posted || (counting && !!row.id)" />
                      <small v-if="issues[index]?.batch">{{ issues[index].batch }}</small>
                    </div>
                    <div :class="{ invalid: issues[index]?.mfd }">
                      <input v-model="row.mfd" type="date" aria-label="生产日期"
                        :disabled="busy || posted || (counting && !!row.id)" />
                      <small v-if="issues[index]?.mfd">{{ issues[index].mfd }}</small>
                    </div>
                  </template>
                  <div v-if="row.serialEnabled" :class="{ invalid: issues[index]?.serial }">
                    <el-input v-model="row.serialText" type="textarea" placeholder="每行一个实物序列号"
                      aria-label="实物序列号" :disabled="busy || posted" />
                    <small v-if="issues[index]?.serial">{{ issues[index].serial }}</small>
                  </div>
                  <span v-if="!row.batchEnabled && !row.serialEnabled">—</span>
                </td>
                <td v-if="!posted" class="remove-line">
                  <el-button
                    link
                    type="danger"
                    :disabled="busy || posted"
                    @click="items.splice(index, 1)"
                    >移除</el-button
                  >
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <footer v-if="items.length" class="actions">
          <el-button v-if="id && !posted && !dirty" type="danger" link :disabled="busy" @click="remove">删除草稿</el-button>
          <el-button v-if="posted" type="warning" plain :disabled="busy" @click="audit">反审核并回滚</el-button>
          <el-button v-if="saleOrigin && posted" type="primary" :disabled="busy"
            @click="backToOrder">返回销售订单配货</el-button>
          <el-button v-if="!posted && (!id || dirty)" type="primary" :loading="busy" @click="save">保存草稿</el-button>
          <el-button v-else-if="!posted" type="primary" :disabled="busy" @click="audit">{{
            counting ? '审核并调整库存' : '审核调拨'
          }}</el-button>
        </footer>
        <div v-if="counting && adjustments.length" class="adjustments">
          <h3>已入账差异单</h3>
          <p v-for="link in adjustments" :key="link.document_id">
            {{ link.kind === 'entry' ? '盘盈入库' : '盘亏出库' }}：{{
              link.document_id
            }}（由此盘点单统一反审核）
          </p>
        </div>
      </main>
      <aside>
        <h3>已保存单据</h3>
        <div class="find">
        <el-input
          v-model="keyword"
          placeholder="按单号查询"
          aria-label="查询单号"
          @keyup.enter="search"
          clearable @clear="search"
        />
        <el-button @click="search" :loading="listLoading">查询</el-button>
        </div>
        <p v-if="listError" class="hint" role="alert">{{ listError }}</p>
        <p v-else-if="!documents.length && !listLoading" class="hint">暂无匹配单据</p>
        <button
          v-for="doc in documents"
          :key="doc.id"
          class="document" :aria-current="doc.id === id ? 'true' : undefined"
          :disabled="busy"
          @click="open(doc.id)"
        >
          <strong>{{ doc.number }}</strong
          ><span>{{
            Number(counting ? doc.state : doc.examine) === 1 ? '已审核' : '草稿'
          }}</span></button
        ><el-pagination v-if="total > 20"
          :pager-count="5"
          v-model:current-page="page"
          :page-size="20"
          :total="total"
          layout="prev,slot,next"
          @current-change="loadList"
        ><span>第 {{ page }} / {{ Math.ceil(total / 20) }} 页</span></el-pagination>
      </aside>
    </div>
    <OperationPopTable v-if="picker" @confirm="choose" @close="picker = false" />
  </section>
</template>

<script setup lang="ts">
import { takeOrder } from '@/views/sales/orderCopy'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { generateBillNumber } from '@/utils/billNumber'
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { serialNumbers, validateMovement } from './movementValidation'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useHttp } from '@/plugins/http'
import { extractApiErrorMessage } from '@/utils/formValidation'
import OperationPopTable from '@/components/operationpoptable/OperationPopTable.vue'
const props = defineProps<{ kind: 'transfer' | 'count' }>()
type Row = Record<string, any>
const counting = computed(() => props.kind === 'count')
const base = computed(() =>
  counting.value ? '/j2-store/verify/documents' : '/j2-store/transfer/documents'
)
const http = useHttp(),
  route = useRoute(),
  router = useRouter()
const header = reactive<Row>({}),
  items = ref<Row[]>([]),
  warehouses = ref<Row[]>([]),
  documents = ref<Row[]>([]),
  adjustments = ref<Row[]>([])
const warehouseOptions = computed(() =>
  warehouses.value.map((w) => ({
    value: String(w.id),
    label: `${w.name}${w.number ? ' · ' + w.number : ''}`
  }))
)
const id = ref(''),
  version = ref(''),
  keyword = ref(''),
  error = ref(''),
  busy = ref(false),
  picker = ref(false),
  page = ref(1),
  total = ref(0)
const saleOrigin = ref('')
const openDocument = useDocumentNavigation()
async function backToOrder() {
  if (!await openDocument.back()) await openDocument({ path: '/sales-booking', query: { orderId: saleOrigin.value } })
}
const original = ref('')
const entry = ref<HTMLElement>()
const listLoading = ref(false)
const listError = ref('')
const retryId = ref('')
const attempted = ref(false)
const issues = computed(() => attempted.value ? validateMovement(items.value, counting.value) : [])
const hasTracking = computed(() => items.value.some(row => row.batchEnabled || row.serialEnabled))
const signature = () => JSON.stringify([header, items.value])
const dirty = computed(() => original.value !== signature())
const posted = computed(() => Number(counting.value ? header.state : header.examine) === 1)
const costLabel = computed(() => counting.value ? '盘盈单位成本' : posted.value ? '实际单位成本' : '预计单位成本')
const status = computed(() => {
  if (busy.value) return '处理中'
  if (retryId.value) return '待重新加载'
  if (posted.value) return '已审核 · 库存已更新'
  if (id.value && dirty.value) return '修改未保存'
  return id.value ? '草稿 · 库存未变' : '新单据'
})
const nextStep = computed(() => {
  if (busy.value) return ''
  if (retryId.value) return '请先读取最新状态，避免重复操作。'
  if (posted.value) return saleOrigin.value ? '调拨已完成，请返回销售订单继续配货。' : '如需更正，请先撤销关联的后续出库。'
  if (!items.value.length) return counting.value ? '选择要盘点的商品，只调整本单列出的库存。' : '选择商品，再填写调出仓、调入仓和数量。'
  if (id.value && !dirty.value) return counting.value ? '核实账面数量与实盘差异，审核后更新库存。' : '核实仓库和数量，审核后库存才会转移。'
  return counting.value ? '保存时读取账面数量，审核后才会调整库存。' : '保存草稿后再审核，保存不会移动库存。'
})
function localTime(value: any) {
  const d = new Date(typeof value === 'number' ? value : String(value).replace(' ', 'T'))
  if (Number.isNaN(d.getTime())) throw Error('单据时间无效')
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}T${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}:${String(d.getSeconds()).padStart(2, '0')}`
}
function unwrap(r: any) {
  if (r.code !== 10000 || r.data == null) throw Error(r.message || '操作失败')
  return r.data
}
function fail(e: any) {
  if (e !== 'cancel' && e !== 'close')
    error.value = extractApiErrorMessage(e, '操作失败，请刷新后重试')
}
function reset() {
  retryId.value = ''
  attempted.value = false
  saleOrigin.value = ''
  Object.keys(header).forEach((k) => delete header[k])
  Object.assign(header, {
    number: generateBillNumber(counting.value ? 'KCPD' : 'DBD'),
    time: localTime(Date.now()),
    data: ''
  })
  id.value = ''
  version.value = ''
  items.value = []
  adjustments.value = []
  error.value = ''
  original.value = signature()
}
if (openDocument.embedded) {
  onBeforeRouteLeave(async () => {
    if (busy.value) return false
    try {
      await discard()
      return !busy.value
    } catch {
      return false
    }
  })
}
async function discard() {
  if (dirty.value && !retryId.value)
    await ElMessageBox.confirm('当前修改尚未保存，是否放弃？', '切换单据', { type: 'warning' })
}
async function newDocument() {
  try {
    await discard()
    reset()
    await router.replace({ query: route.query.kind ? { kind: route.query.kind } : {} })
  } catch (e) {
    fail(e)
  }
}
let listRequest = 0
async function loadList() {
  const request = ++listRequest
  listError.value = ''
  listLoading.value = true
  try {
    const r = unwrap(await http.get(base.value, { pageIndex: page.value, pageSize: 20, number: keyword.value }))
    if (request !== listRequest) return
    documents.value = r.rows
    total.value = Number(r.total)
    const lastPage = Math.max(1, Math.ceil(total.value / 20))
    if (!r.rows.length && page.value > lastPage) {
      page.value = lastPage
      await loadList()
    }
  } catch {
    if (request !== listRequest) return
    documents.value = []
    total.value = 0
    listError.value = '列表加载失败，请重新查询。'
  } finally {
    if (request === listRequest) listLoading.value = false
  }
}
function search() {
  page.value = 1
  return loadList()
}
async function reload(identifier: string) {
  const r = unwrap(await http.get(base.value + '/' + encodeURIComponent(identifier)))
  if (String(r.header.id) !== identifier) throw new Error('返回的单据与所选单据不符')
  const time = localTime(r.header.time)
  const lines = r.items.map((row: Row) => {
    const p = r.goods.find((g: Row) => String(g.id) === String(row.goods)) || {}
    return {
      ...row,
      name: p.name || row.goods,
      number: p.number,
      nums: Number(row.nums),
      counted: row.counted == null ? null : Number(row.counted),
      price: Number(row.price),
      batchEnabled: Number(p.batch) === 1,
      serialEnabled: Number(p.serial) === 1,
      mfd: row.mfd ? String(row.mfd).slice(0, 10) : null,
      serialText: JSON.parse(row.serial || '[]').join('\n')
    }
  })
  // Do not switch ids while the previous document's fields are still on screen.
  Object.keys(header).forEach((k) => delete header[k])
  Object.assign(header, r.header, { time })
  version.value = r.version
  adjustments.value = r.adjustments || []
  items.value = lines
  id.value = identifier
  attempted.value = false
  retryId.value = ''
  original.value = signature()
}
async function refreshDetail() {
  if (!retryId.value || busy.value) return
  busy.value = true
  error.value = ''
  try {
    await reload(retryId.value)
    await router.replace({ query: { ...route.query, id: id.value, fromSales: saleOrigin.value || undefined } })
    await loadList()
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
async function open(identifier: string) {
  if (busy.value) return
  busy.value = true
  try {
    await discard()
    error.value = ''
    const same = identifier === id.value || retryId.value === identifier
    await reload(identifier)
    if (!same) saleOrigin.value = ''
    await router.replace({ query: { ...route.query, id: identifier, fromSales: saleOrigin.value || undefined } })
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
function choose(products: Row[]) {
  if (products.length + items.value.length > 200) {
    ElMessage.warning('每张单据最多 200 行商品')
    return
  }
  for (const p of products) {
    let unit = String(p.unit || '')
    if (unit === '-1') unit = String(JSON.parse(p.units || '[]')[0]?.source || '')
    items.value.push({
      goods: String(p.id),
      name: p.name,
      number: p.number || p.code,
      attr: p.selectedAttr || '',
      unit,
      warehouse: '',
      storehouse: '',
      nums: Number(p.quantity || 1),
      counted: null,
      price: Number(p.purchasePrice ?? p.buy ?? 0),
      batch: '',
      mfd: null,
      serialText: '',
      batchEnabled: Number(p.batch) === 1,
      serialEnabled: Number(p.serial) === 1
    })
  }
  picker.value = false
}
function payload() {
  if (!items.value.length) throw Error('请先选择商品')
  return {
    id: id.value || undefined,
    version: version.value || undefined,
    number: header.number,
    time: header.time.replace('T', ' '),
    data: header.data,
    items: items.value.map((row) => ({
      ...row,
      serial: JSON.stringify(serialNumbers(row.serialText)),
      mfd: row.mfd || null
    }))
  }
}
async function save() {
  if (busy.value || posted.value || retryId.value || !items.value.length) return
  error.value = ''
  attempted.value = true
  if (!header.time || issues.value.some(row => Object.keys(row).length)) {
    await nextTick()
    const field = entry.value?.querySelector<HTMLElement>('.invalid')
    field?.scrollIntoView?.({block:'center', inline:'nearest'})
    field?.querySelector<HTMLElement>('input:not(:disabled), textarea:not(:disabled)')?.focus({preventScroll:true})
    return
  }
  try {
    busy.value = true
    const saved = String(unwrap(await http.post(base.value, payload())))
    retryId.value = saved
    await reload(saved)
    await router.replace({ query: { ...route.query, id: id.value, fromSales: saleOrigin.value || undefined } })
    await loadList()
    ElMessage.success(
      counting.value ? '盘点快照和实盘数量已保存，尚未调整库存' : '调拨草稿已保存，尚未移动库存'
    )
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
async function audit() {
  if (busy.value || dirty.value || !id.value || retryId.value) return
  try {
    await ElMessageBox.confirm(
      posted.value
        ? '将撤回本单原库存影响；有后续销售或出库时须先撤销后续业务。'
        : counting.value
          ? '将按当前盘点快照和实盘数量入账差异，是否继续？'
          : '将从调出仓扣减并向调入仓增加库存，是否继续？',
      '确认库存操作',
      { type: 'warning' }
    )
    busy.value = true
    error.value = ''
    const target = posted.value ? 0 : 1
    unwrap(
      await http.post(
        counting.value ? `${base.value}/${id.value}/audit` : `${base.value}/audit`,
        counting.value
          ? { target, version: version.value }
          : { target, ids: [id.value], versions: { [id.value]: version.value } }
      )
    )
    retryId.value = id.value
    await reload(id.value)
    await loadList()
    ElMessage.success('库存操作已完成')
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
async function remove() {
  if (busy.value || dirty.value || !id.value || posted.value || retryId.value) return
  try {
    await ElMessageBox.confirm('删除未审核草稿，保留操作历史，是否继续？', '删除草稿', {
      type: 'warning'
    })
    busy.value = true
    unwrap(
      await http.post(
        counting.value ? `${base.value}/${id.value}/delete` : `${base.value}/delete`,
        counting.value
          ? { version: version.value }
          : { ids: [id.value], versions: { [id.value]: version.value } }
      )
    )
    reset()
    await router.replace({ query: route.query.kind ? { kind: route.query.kind } : {} })
    await loadList()
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
function consumeTransfer() {
  if (counting.value) return
  return takeOrder('transfer', busy.value || dirty.value || !!id.value || !!route.query.id)
}
function applyTransfer(sale: ReturnType<typeof consumeTransfer>) {
  if (!sale) return
  reset()
  saleOrigin.value = sale.id
  header.data = '为销售订单 ' + sale.number + ' 调拨备货'
  items.value = sale.items.map(item => ({
    goods:item.goods, name:item.name, number:item.number, attr:item.attr || '', unit:item.unit,
    warehouse:item.warehouse, storehouse:item.destination, nums:item.nums, price:item.buy ?? 0,
    batch:'', mfd:null, serialText:'', batchEnabled:item.plan.batch, serialEnabled:item.plan.serial
  }))
}
usePageRevisit(() => applyTransfer(consumeTransfer()))
onMounted(async () => {
  reset()
  const source = router.currentRoute.value
  // Claim this navigation's handoff before awaiting options. A later visit owns its own copy.
  const sale = consumeTransfer()
  busy.value = true
  try {
    const options = unwrap(await http.get(`${base.value}/options`))
    if (router.currentRoute.value !== source) return
    warehouses.value = options.warehouses
    if (typeof source.query.id === 'string') {
      retryId.value = source.query.id
      if (!counting.value && typeof source.query.fromSales === 'string') saleOrigin.value = source.query.fromSales
      await reload(retryId.value)
    } else {
      applyTransfer(sale)
    }
  } catch (e) {
    if (router.currentRoute.value !== source) return
    applyTransfer(sale)
    fail(e)
  } finally {
    busy.value = false
  }
  if (router.currentRoute.value === source) await loadList()
})
</script>

<style scoped>
.movement-workspace {
  min-width: 0;
}
header,
.actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}
.step { flex: 1; min-width: min(230px, 100%); line-height: 1.6; }
header, .actions, .find, .picker-row { font-size: 14px; }
.actions { margin: 14px 0 0; justify-content: flex-end; }
.actions .el-button + .el-button { margin: 0; }
.find, .picker-row { display: flex; align-items: center; gap: 10px; }
.picker-row { margin-bottom: 10px; }
aside h3 { font-size: 16px; margin: 0 0 14px; }
.document[aria-current="true"] { border-color: var(--el-color-primary); background: var(--el-color-primary-light-9); }
.invalid small { display: block; color: var(--el-color-danger); font-size: 12px; line-height: 1.5; }
.invalid > input, .invalid :deep(.el-form-item__content > input) { border-color: var(--el-color-danger); }
.invalid :deep(.el-select__wrapper), .invalid :deep(.el-input__wrapper), .invalid :deep(.el-textarea__inner) {
  box-shadow: 0 0 0 1px var(--el-color-danger) inset;
}
.el-alert {
  margin-bottom: 14px;
}
.layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 270px;
  gap: 18px;
}
main,
aside {
  background: white;
  border-radius: 10px;
  padding: 18px;
}
.head-form {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr) minmax(0, 1fr);
  gap: 14px;
}
.hint {
  color: #64748b;
  font-size: 13px;
}
.table-scroll {
  overflow: auto;
}
table {
  width: 100%;
  border-collapse: collapse;
}
th,
td {
  text-align: left;
  border-bottom: 1px solid #e2e8f0;
  padding: 12px;
  min-width: 96px;
  font-size: 14px;
}
td:has(.el-select) { min-width: 155px; }
td.product { min-width: 135px; }
td.remove-line, th:last-child { min-width: 46px; }
th {
  background: #f1f5f9;
}
td div {
  font-size: 12px;
  color: #64748b;
}
input {
  font: inherit;
  padding: 8px;
  border: 1px solid #cbd5e1;
  border-radius: 5px;
  width: 100%;
  box-sizing: border-box;
}
input:disabled {
  background: #f1f5f9;
}
.document {
  display: flex;
  flex-direction: column;
  gap: 7px;
  text-align: left;
  width: 100%;
  padding: 12px;
  margin-top: 10px;
  border: 1px solid #dbe3ed;
  border-radius: 7px;
  background: white;
  cursor: pointer;
}
.document span {
  color: #64748b;
}
.adjustments {
  margin-top: 20px;
  overflow-wrap: anywhere;
}
.layout > *, .head-form > *, .table-scroll { min-width: 0; max-width: 100%; }
.document { overflow-wrap: anywhere; }
@media (max-width: 1200px) {
  .layout { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 820px) {
  .head-form { grid-template-columns: minmax(0, 1fr); gap: 0; }
  main, aside { padding: 14px; }
  table, tbody { display: block; }
  thead { display: none; }
  tr { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); }
  tr td, tr td:has(.el-select) { min-width: 0; padding: 7px; overflow-wrap: anywhere; }
  td[data-label]::before { content: attr(data-label); display: block; color: var(--el-text-color-secondary); margin-bottom: 5px; }
  td.product, td[data-label="批次 / 序列号"], td[data-label="调出仓库"], td[data-label="调入仓库"], td[data-label="盘点仓库"] { grid-column: 1 / -1; }
  td.product { background: var(--el-fill-color-light); }
}
</style>
