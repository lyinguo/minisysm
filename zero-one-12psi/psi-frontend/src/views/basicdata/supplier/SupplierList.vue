<template>
  <div class="supplier-page">
    <div class="toolbar" role="search">
      <el-input v-model="search.name" clearable placeholder="供应商名称" @keyup.enter="query" />
      <el-input v-model="search.code" clearable placeholder="供应商编号" @keyup.enter="query" />
      <el-button type="primary" :icon="Search" @click="query">查询</el-button>
      <el-button :icon="RefreshLeft" @click="reset">重置</el-button>
      <el-button @click="expanded = !expanded" :aria-expanded="expanded">{{ expanded ? '收起筛选' : '更多筛选' }}</el-button>
      <div class="tools">
        <el-button type="primary" :icon="Plus" @click="add">新增</el-button>
        <el-button @click="openBatch">导入 / 导出</el-button>
        <el-button :icon="Refresh" @click="reloadSupplier">刷新</el-button>
      </div>
    </div>
    <el-alert v-if="taskId" type="info" :closable="false">
      当前仅显示任务关联的供应商 · 档案 ID {{ taskId }}
      <el-button link type="primary" @click="reset">查看全部供应商</el-button>
    </el-alert>
    <div v-if="expanded" class="filters">
      <OwnershipFields v-model:organization="search.frame" v-model:owner-user="search.belongUser"
        :directory="directory" :error="directoryError" :loading="loadingDirectory" filtering @retry="reloadDirectory" />
      <el-select v-model="search.category" clearable filterable allow-create default-first-option placeholder="供应商类别">
          <el-option v-for="item in choices.srCategory" :key="item" :value="item" :label="item" />
        </el-select>
      <el-input v-model="search.remark" clearable placeholder="备注" @keyup.enter="query" />
    </div>
    <el-alert v-if="directoryError" type="warning" :closable="false">
      {{ directoryError }}
      <el-button link type="primary" @click="reloadDirectory">重新加载</el-button>
    </el-alert>
    <NormalTable ref="supplierTable" v-loading="loading || opening || deleting" :tabdata="page"
      :istabmultiple="true" :istabpage="false" height="auto" min-height="205px"
      @selection-change="selected = $event">
      <template #columns>
        <el-table-column prop="name" label="供应商名称" min-width="175" />
        <el-table-column prop="number" label="供应商编号" min-width="184">
          <template #default="{row}">
            <span v-if="!row.number || row.name === row.number" class="warning">{{ row.number || '缺少编号' }} · 待修正</span>
            <span v-else>{{ row.number }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="供应商类别" min-width="104" />
        <el-table-column label="所属组织" min-width="162">
          <template #default="{row}">{{ department(row) }}</template>
        </el-table-column>
        <el-table-column label="所属用户（跟进人）" min-width="172">
          <template #default="{row}">
            <span v-if="directory && !directory.matches(row.frame, row.user)" class="warning">归属异常</span>
            <span v-else>{{ owner(row) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="应付余额（元）" min-width="136" align="right">
          <template #default="{row}">{{ formatAmount(row.balance) }}</template>
        </el-table-column>
        <el-table-column label="操作" fixed="right" width="248" align="center">
          <template #default="{row}">
            <div v-if="row.id" class="actions">
              <el-button link type="primary" @click="catalogSupplier=row">供应商品</el-button>
              <el-button link type="primary" @click="openSupplier(row, 'view')">详情</el-button>
              <el-button link type="primary" @click="openSupplier(row, 'edit')">编辑</el-button>
              <el-button link type="danger" @click="remove(row)">删除</el-button>
            </div>
          </template>
        </el-table-column>
      </template>
    </NormalTable>
    <SupplyLinks v-if="catalogSupplier" :subject="{id:String(catalogSupplier.id),name:catalogSupplier.name || '',number:catalogSupplier.number}" reverse @close="catalogSupplier=null" />
    <nav class="supplier-pager" aria-label="供应商分页">
      <span class="page-summary" role="status">
        {{ loading ? `正在加载第 ${requestedPage} 页…` : `共 ${page.total} 条 · 第 ${page.pageIndex} / ${pageCount} 页` }}
      </span>
      <el-select aria-label="每页条数" :model-value="requestedSize" class="page-size" @change="changeSize">
        <el-option v-for="size in [20, 30, 60, 90, 150, 300]" :key="size" :value="size" :label="`${size} 条/页`" />
      </el-select>
      <el-pagination background layout="prev, pager, next" :pager-count="5"
        :total="page.total" :page-size="requestedSize" :current-page="requestedPage"
        @update:current-page="turnPage" />
      <div class="page-jump">
        <span>前往</span>
        <el-input v-model="jumpInput" aria-label="跳转页码" inputmode="numeric" :disabled="!page.total"
          @keydown.enter.prevent="jump" @focus="selectPageNumber" />
        <span>页</span>
        <el-button plain type="primary" :disabled="!page.total" @click="jump">跳转</el-button>
      </div>
    </nav>

    <el-dialog v-model="visible" :title="mode === 'add' ? '新增供应商' : viewing ? '供应商详情' : '编辑供应商'"
      width="min(800px, 95vw)" :close-on-click-modal="false" destroy-on-close append-to-body>
      <el-tabs v-model="tab">
        <el-tab-pane label="基础资料" name="basic">
          <el-form label-position="top" :disabled="viewing || saving">
            <div class="pair">
              <el-form-item required label="供应商名称">
                <el-input v-model="form.name" maxlength="32" placeholder="请输入供应商全称" />
              </el-form-item>
              <el-form-item :required="mode === 'edit'" label="供应商编号" :error="sameCode ? '编号不能与供应商名称相同' : ''">
                <span v-if="mode === 'add'">保存后自动生成</span>
                <el-input v-else v-model="form.number" maxlength="32" placeholder="填写唯一编号，例如 SUP-001" />
              </el-form-item>
            </div>
            <el-alert v-if="originalWarning" :title="originalWarning" type="warning" :closable="false" />
            <div v-if="viewing" class="pair">
              <el-form-item label="所属组织"><el-input :model-value="department(form)" /></el-form-item>
              <el-form-item label="所属用户（跟进人）"><el-input :model-value="owner(form)" /></el-form-item>
            </div>
            <OwnershipFields v-else v-model:organization="form.frame" v-model:owner-user="form.user"
              :directory="directory" :error="directoryError" :loading="loadingDirectory" partner="供应商" @retry="reloadDirectory" />
            <div class="pair">
              <el-form-item label="供应商类别">
                <el-select v-model="form.category" filterable allow-create default-first-option>
                  <el-option v-for="option in categories" :key="option" :value="option" :label="option" />
                </el-select>
              </el-form-item>
              <el-form-item label="应付余额（元）">
                <el-input :model-value="formatAmount(form.balance)" disabled />
              </el-form-item>
              <el-form-item label="开户银行"><el-input v-model="form.bank" maxlength="32" /></el-form-item>
              <el-form-item label="银行账号"><el-input v-model="form.account" maxlength="64" /></el-form-item>
              <el-form-item label="纳税号码"><el-input v-model="form.taxNo" maxlength="64" /></el-form-item>
              <el-form-item label="增值税税率（%）">
                <el-input-number v-model="percent" :min="0" :max="100" :controls="false" />
              </el-form-item>
            </div>
            <el-form-item label="备注"><el-input v-model="form.remark" type="textarea" maxlength="256" /></el-form-item>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="联系资料" name="contacts">
          <el-form-item v-if="legacyNote" label="原联系资料">
            <el-input v-model="legacyNote" type="textarea" :rows="4" :readonly="viewing" @input="noteEdited = true" />
          </el-form-item>
          <template v-else>
            <el-button v-if="!viewing" type="primary" plain :icon="Plus" @click="newContact">新增联系人</el-button>
            <el-empty v-if="!contacts.length" description="暂无联系人" :image-size="60" />
            <div v-for="(contact, index) in contacts" :key="index" class="contact">
              <div class="contact-title">
                <el-checkbox :model-value="contact.isMain" :disabled="viewing || contact.isMain" @change="makeMain(index)">主联系人</el-checkbox>
                <el-button v-if="!viewing" link type="danger" @click="deleteContact(index)">移除</el-button>
              </div>
              <div class="pair" @input="contactsEdited = true">
                <el-input v-model="contact.name" :disabled="viewing" placeholder="联系人姓名" />
                <el-input v-model="contact.phone" :disabled="viewing" placeholder="联系电话" />
                <el-input v-model="contact.address" :disabled="viewing" placeholder="联系地址" />
                <el-input v-model="contact.remark" :disabled="viewing" placeholder="联系备注" />
              </div>
            </div>
          </template>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <el-button @click="visible = false">{{ viewing ? '关闭' : '取消' }}</el-button>
        <el-button v-if="!viewing" type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="batchVisible" title="供应商导入 / 导出" width="min(680px, 95vw)" append-to-body>
      <el-tabs v-model="batchTab">
        <el-tab-pane label="导入数据" name="import">
          <p>每批最多 500 行，共用下方的负责团队。编号留空自动生成，已有编号和名称须分别唯一。税率用小数填写，例如 0.13 表示 13%。任意一行失败将取消整批导入。</p>
          <OwnershipFields v-model:organization="batch.frame" v-model:owner-user="batch.user" partner="供应商"
            :directory="directory" :error="directoryError" :loading="loadingDirectory" @retry="reloadDirectory" />
          <ImportTemplatePicker v-if="batchVisible && batchTab === 'import'" business="supplier">
            <el-button type="primary" :loading="importing" @click="upload">上传模板</el-button>
          </ImportTemplatePicker>
        </el-tab-pane>
        <el-tab-pane label="导出数据" name="export">
          <p>导出已勾选的 {{ selected.length }} 家供应商。</p>
          <el-button type="primary" :disabled="!selected.length" @click="exportSelected">导出所选供应商</el-button>
        </el-tab-pane>
      </el-tabs>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { useBusinessChoices } from '@/composables/useBusinessSettings'
const choices = useBusinessChoices()
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Plus, Refresh, RefreshLeft } from '@element-plus/icons-vue'
import { taskPartner } from '@/utils/taskPartner'
import { useRoute } from 'vue-router'
import { usePageRevisit } from '@/composables/usePageRevisit'
import ImportTemplatePicker from '@/views/sysmanage/import/ImportTemplatePicker.vue'
import { exportRecords } from '@/utils/masterWorkbook'
import NormalTable from '@/components/normaltable/NormalTable.vue'
import { createPageDTO } from '@/components/normaltable/type'
import { SupplierAPI, type Supplier } from '@/apis/basicdata/supplier'
import SupplyLinks from '../SupplyLinks.vue'
import OwnershipFields from '../customer/OwnershipFields.vue'
import { useOwnershipDirectory } from '../customer/useOwnershipDirectory'
import { readContacts, writeContacts, ratePercent, storedRate, type Contact } from './supplierFields'

const catalogSupplier = ref<Supplier|null>(null)
const emptySearch = () => ({ name: '', code: '', category: '', frame: '', belongUser: '', remark: '' })
const search = reactive(emptySearch())
const filters = ref(emptySearch())
const expanded = ref(false)
const page = ref(createPageDTO<Supplier>({ pageSize: 20 }))
const supplierTable = ref<{ tableRef?: { setScrollTop: (top: number) => void } } | null>(null)
// Keep navigation responsive during a request. Only a successful response replaces the rows.
const requestedPage = ref(page.value.pageIndex)
const requestedSize = ref(page.value.pageSize)
const jumpInput = ref('1')
const pageCount = computed(() => Math.max(1, Math.ceil(page.value.total / requestedSize.value)))
const selected = ref<Supplier[]>([])
const loading = ref(false)
const { directory, loadingDirectory, directoryError, loadDirectory, reloadDirectory } = useOwnershipDirectory()
let requestVersion = 0
const formatAmount = (n: number) => n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 4 })
const department = (row: { frame: string }) => directory.value?.paths.get(row.frame) || (loadingDirectory.value ? '加载中…' : directoryError.value ? '暂不可用' : '组织已失效')
const owner = (row: { user: string }) => directory.value?.users.get(row.user)?.label || (loadingDirectory.value ? '加载中…' : directoryError.value ? '暂不可用' : '请重新分配')

function displayPage(index: number, size: number) {
  requestedPage.value = index
  requestedSize.value = size
  jumpInput.value = String(index)
}

async function loadList(index = requestedPage.value, size = requestedSize.value, scrollToTop = false) {
  const version = ++requestVersion
  displayPage(index, size)
  loading.value = true
  try {
    const getPage = (pageIndex: number) => SupplierAPI.getSupplierList({ ...filters.value, pageIndex, pageSize: size })
    const data = taskId.value
      ? await taskPartner(taskId.value, getPage, () => version === requestVersion)
      : (await getPage(index)).data
    if (version !== requestVersion) return
    if (!data) throw new Error('未收到供应商数据')
    const total = Number(data.total)
    const last = Math.max(1, Math.ceil(total / size))
    if (index > last) return void loadList(last, size, true)
    page.value = { pageIndex: index, pageSize: size, rows: data.rows, total, pages: last }
    selected.value = []
    if (scrollToTop) {
      await nextTick()
      if (version === requestVersion) supplierTable.value?.tableRef?.setScrollTop(0)
    }
  } catch (error) {
    if (version !== requestVersion) return
    displayPage(page.value.pageIndex, page.value.pageSize)
    ElMessage.error(error instanceof Error ? error.message : '加载供应商失败')
  } finally {
    if (version === requestVersion) loading.value = false
  }
}

function turnPage(index: number) {
  if (index === requestedPage.value) {
    jumpInput.value = String(index)
    supplierTable.value?.tableRef?.setScrollTop(0)
    return
  }
  void loadList(index, requestedSize.value, true)
}
function changeSize(size: number) { void loadList(1, size, true) }
function selectPageNumber(event: FocusEvent) {
  if (event.target instanceof HTMLInputElement) event.target.select()
}
function jump() {
  const value = jumpInput.value.trim()
  const index = Number(value)
  if (!/^\d+$/.test(value) || index < 1 || index > pageCount.value) {
    ElMessage.warning(`请输入 1 至 ${pageCount.value} 之间的整数页码`)
    jumpInput.value = String(requestedPage.value)
    return
  }
  turnPage(index)
}
function query() {
  taskId.value = ''
  filters.value = { ...search, name: search.name.trim(), code: search.code.trim() }
  void loadList(1, requestedSize.value, true)
}
function reset() { Object.assign(search, emptySearch()); query() }
function refresh() { void loadDirectory(); void loadList() }
function reloadSupplier() { void reloadDirectory(); void loadList() }
const route = useRoute()
const taskId = ref('')
function enterPage() {
  taskId.value = typeof route?.query?.partnerId === 'string' ? route.query.partnerId : ''
  if (taskId.value && typeof route.query.number === 'string') {
    void loadDirectory()
    Object.assign(search, emptySearch(), { code: route.query.number })
    selected.value = []
    page.value = createPageDTO<Supplier>({ pageSize: requestedSize.value })
    filters.value = { ...search }
    void loadList(1, requestedSize.value, true)
  } else refresh()
}
onMounted(enterPage)
usePageRevisit(enterPage)

const blank = () => ({
  id: '', name: '', number: '', category: choices.value.srCategory[0], frame: '', user: '', bank: '', account: '', taxNo: '',
  balance: 0, rate: 0, remark: '', contacts: '[]'
})
const form = ref(blank())
const mode = ref<'add' | 'edit' | 'view'>('add')
const viewing = computed(() => mode.value === 'view')
const visible = ref(false)
const tab = ref('basic')
const opening = ref(false)
const saving = ref(false)
const deleting = ref(false)
const percent = ref(0)
const originalWarning = ref('')
const contacts = ref<Contact[]>([])
const legacyNote = ref('')
const noteEdited = ref(false)
const contactsEdited = ref(false)
const categories = computed(() => [...new Set([...choices.value.srCategory, form.value.category].filter(Boolean))])
const sameCode = computed(() => !!form.value.name.trim() &&
  form.value.name.trim().toLowerCase() === form.value.number.trim().toLowerCase())

function showForm(type: typeof mode.value, values = blank()) {
  mode.value = type
  tab.value = 'basic'
  originalWarning.value = ''
  if (type === 'add' && directory.value?.me) {
    values.frame = directory.value.me.frame
    values.user = directory.value.me.id
  }
  form.value = values
  percent.value = ratePercent(values.rate)
  const parsed = readContacts(values.contacts)
  contacts.value = parsed.rows
  legacyNote.value = parsed.note
  contactsEdited.value = noteEdited.value = false
  const options = directory.value
  if (type !== 'add' && options && !options.matches(values.frame, values.user)) {
    originalWarning.value = `原归属异常。原组织「${options.paths.get(values.frame) || values.frame || '未填写'}」，原用户「${options.users.get(values.user)?.label || values.user || '未填写'}」。`
    if (type === 'edit') {
      if (!options.paths.has(values.frame)) values.frame = ''
      values.user = ''
    }
  }
  visible.value = true
}
function add() { if (!opening.value) showForm('add') }

async function openSupplier(row: Supplier, type: 'view' | 'edit') {
  if (opening.value) return
  if (type === 'edit' && (!directory.value || loadingDirectory.value)) return ElMessage.warning('请先加载组织和用户')
  opening.value = true
  try {
    const { data } = await SupplierAPI.getSupplierDetail(row.id)
    if (!data) throw new Error('供应商不存在，请刷新')
    showForm(type, { ...data, balance: row.balance })
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '无法加载供应商详情')
  } finally {
    opening.value = false
  }
}

function newContact() {
  contacts.value.push({ name: '', phone: '', address: '', remark: '', isMain: !contacts.value.length })
  contactsEdited.value = true
}
function makeMain(i: number) {
  contacts.value.forEach((item, pos) => { item.isMain = pos === i })
  contactsEdited.value = true
}
function deleteContact(i: number) {
  contacts.value.splice(i, 1)
  if (contacts.value.length && !contacts.value.some(c => c.isMain)) makeMain(0)
  contactsEdited.value = true
}

function validTeam(row: { frame: string; user: string }) {
  if (!loadingDirectory.value && directory.value?.matches(row.frame, row.user)) return true
  ElMessage.warning('请选择所属组织和该组织的跟进人')
  return false
}
async function save() {
  if (saving.value || viewing.value) return
  const values = form.value
  if (!values.name.trim() || (mode.value === 'edit' && (!values.number.trim() || sameCode.value))) {
    tab.value = 'basic'
    return ElMessage.warning(sameCode.value ? '供应商名称和编号不能相同' : !values.name.trim() ? '请填写供应商名称' : '请填写供应商编号')
  }
  if (!validTeam(values)) { tab.value = 'basic'; return }
  if (!Number.isFinite(percent.value) || percent.value < 0 || percent.value > 100) {
    tab.value = 'basic'
    return ElMessage.warning('请填写 0 至 100 之间的税率')
  }
  if (contactsEdited.value && contacts.value.some(c => !c.name && !c.phone && !c.address && !c.remark)) {
    tab.value = 'contacts'
    return ElMessage.warning('请填写或移除空白联系人')
  }
  saving.value = true
  try {
    const payload = {
      ...values, code: values.number, rate: storedRate(values.rate, percent.value),
      contacts: noteEdited.value && !contactsEdited.value ? legacyNote.value || '[]'
        : writeContacts(values.contacts, contacts.value, contactsEdited.value)
    }
    const result = mode.value === 'edit'
      ? await SupplierAPI.updateSupplier(values.id, payload)
      : await SupplierAPI.addSupplier(payload)
    visible.value = false
    ElMessage.success(mode.value === 'add' ? result.message : '供应商已保存')
    await loadList()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '保存失败')
    void loadDirectory()
  } finally {
    saving.value = false
  }
}

async function remove(row: Supplier) {
  if (deleting.value) return
  try {
    await ElMessageBox.confirm(`确定删除「${row.name}」（编号 ${row.number || '未填写'}）吗？`, '删除供应商',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' })
  } catch { return }
  deleting.value = true
  try {
    await SupplierAPI.deleteSupplier([row.id])
    ElMessage.success('供应商已删除')
    await loadList()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '删除失败')
  } finally {
    deleting.value = false
  }
}

const batchVisible = ref(false)
const importing = ref(false)
const batchTab = ref('import')
const batch = reactive({ frame: '', user: '' })
function openBatch() {
  batch.frame = directory.value?.me?.frame || ''
  batch.user = directory.value?.me?.id || ''
  batchTab.value = selected.value.length ? 'export' : 'import'
  batchVisible.value = true
}
function upload() {
  if (!validTeam(batch)) return
  const team = { ...batch }
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.xlsx,.xls'
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file) return
    importing.value = true
    try {
      const body = new FormData()
      body.append('file', file)
      body.append('frame', team.frame)
      body.append('user', team.user)
      const { data } = await SupplierAPI.importSupplier(body)
      ElMessage.success(`成功导入 ${data.successCount} 家供应商`)
      batchVisible.value = false
      await loadList()
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '导入失败')
    } finally {
      importing.value = false
    }
  }
  input.click()
}
function exportSelected() {
  exportRecords(selected.value.map(row => {
    const { rows, note } = readContacts(row.contacts)
    const main = rows.find(contact => contact.isMain) ?? rows[0]
    return {
      供应商编号: row.number, 供应商名称: row.name, 供应商类别: row.category, 所属组织: department(row),
      跟进人: directory.value?.matches(row.frame, row.user) ? owner(row) : '请重新分配',
      应付余额: row.balance, 联系人: main?.name ?? '', 联系电话: main?.phone ?? '', 原联系资料: note, 备注: row.remark
    }
  }), '供应商数据.xlsx')
}
</script>

<style scoped>
.supplier-page {
  box-sizing: border-box; height: 100%; min-width: 0; display: flex; flex-direction: column;
  background: #fff; border: 1px solid #e5eaf1; border-radius: 12px; padding: 18px;
}
.toolbar, .filters, .supplier-pager { flex-shrink: 0; }
.supplier-page :deep(.table-footer) { display: none; }
.supplier-pager, .page-jump { display: flex; align-items: center; gap: 8px; }
.supplier-pager { flex-wrap: wrap; padding-top: 14px; gap: 12px; font-size: 14px; color: #52657e; }
.page-summary { margin-right: auto; font-variant-numeric: tabular-nums; }
.page-size { width: 118px; }
.supplier-pager :deep(.el-pagination) { padding: 0; gap: 0; }
.page-jump .el-input { width: 64px; }
.page-jump :deep(.el-input__inner) { text-align: center; }
.toolbar, .tools, .actions, .contact-title { display: flex; align-items: center; gap: 10px; }
.toolbar, .tools { flex-wrap: wrap; }
.toolbar { margin-bottom: 14px; }
.toolbar > .el-input { width: 165px; }
.tools { margin-left: auto; }
.toolbar .el-button, .actions .el-button { margin: 0; }
.actions { justify-content: center; flex-wrap: nowrap; white-space: nowrap; gap: 12px; }
.warning { color: #9a5600; }
.pair, .filters { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 16px; }
.filters { grid-template-columns: 2fr 1fr 1fr; padding: 10px; background: #f6f8fc; margin-bottom: 12px; }
.pair .el-input-number { width: 100%; }
.contact-title { justify-content: space-between; }
.contact .pair { row-gap: 10px; margin-bottom: 12px; }
.el-alert { margin-bottom: 12px; overflow-wrap: anywhere; }
@media(max-width: 760px) {
  .tools { margin-left: 0; }
  .filters, .pair { grid-template-columns: 1fr; row-gap: 8px; }
  .supplier-page { padding: 10px; }
}
</style>
