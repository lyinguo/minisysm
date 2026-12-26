<script setup lang="ts">
import { computed, onMounted, ref, reactive } from 'vue'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
import { downloadExportBlob } from '@/utils/reportMappers'

type ExportKind = 'simple' | 'detail'
type Item = Record<string, any>
const props = defineProps<{
  type: 'receipt' | 'payment'
  register: boolean
  busy: boolean
  api: {
    list: (query: Record<string, unknown>) => Promise<{ rows: Item[]; total: number }>
    export: (kind: ExportKind, query: Record<string, unknown>) => Promise<unknown>
  }
}>()
const emit = defineEmits<{ create: []; open: [id: string]; import: [] }>()
const receipt = props.type === 'receipt'
const label = receipt ? '收款' : '付款'
const partner = receipt ? '客户' : '供应商'
const partnerKey = receipt ? 'customer' : 'supplier'
const initial = { number: '', partner: '', examine: '' }
const filters = reactive({ ...initial })
const applied = ref({ ...initial })
const items = ref<Item[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const loading = ref(false)
const exporting = ref(false)
const listError = ref('')
let request = 0
const query = computed(() => ({
  number: applied.value.number,
  [partnerKey]: applied.value.partner,
  examine: applied.value.examine
}))

async function loadList(index = page.value) {
  const current = ++request
  loading.value = true
  listError.value = ''
  try {
    const result = await props.api.list({ ...query.value, pageIndex: index, pageSize })
    if (current !== request) return
    // 删除当前页最后一张草稿后，回到仍有数据的最后一页。
    const last = Math.max(1, Math.ceil(result.total / pageSize))
    if (index > last) {
      await loadList(last)
      return
    }
    page.value = index
    items.value = result.rows
    total.value = result.total
  } catch (failure) {
    if (current !== request) return
    items.value = []
    total.value = 0
    listError.value = extractErrorMessage(failure)
  } finally {
    if (current === request) loading.value = false
  }
}

function search() {
  applied.value = { ...filters }
  return loadList(1)
}

function reset() {
  Object.assign(filters, initial)
  return search()
}

async function fileAction(kind: ExportKind | 'import') {
  if (props.busy || exporting.value) return
  if (kind === 'import') return emit('import')
  exporting.value = true
  listError.value = ''
  try {
    downloadExportBlob(await props.api.export(kind, { ...query.value }), label + '单-' + kind + '.xlsx')
  } catch (failure) {
    listError.value = extractErrorMessage(failure)
  } finally {
    exporting.value = false
  }
}

defineExpose({ loadList, reset })
onMounted(() => loadList())
usePageRevisit(() => loadList())
</script>

<template>
  <header class="workspace-heading">
    <div>
      <h2>{{ register ? label + '记录' : partner + label }}</h2>
      <p>{{ register ? '打开草稿继续核对，已审核单据可查核销明细。' : '先保存草稿，核对原单后再确认' + label + '。' }}</p>
    </div>
    <div class="file-actions">
      <el-dropdown trigger="click" :disabled="busy || exporting" @command="fileAction">
        <el-button :loading="exporting" :disabled="busy">导入 / 导出</el-button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="import">模板导入</el-dropdown-item>
            <el-dropdown-item command="simple" divided>导出汇总</el-dropdown-item>
            <el-dropdown-item command="detail">导出账户明细</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <el-button :type="register ? 'default' : 'primary'" :disabled="busy" @click="emit('create')">新建{{ label }}草稿</el-button>
    </div>
  </header>
  <el-alert v-if="listError" :title="listError" type="error" :closable="false" show-icon />
  <form class="toolbar" role="search" @submit.prevent="search">
    <el-input v-model="filters.number" :placeholder="label + '单编号'" :aria-label="label + '查询编号'" clearable />
    <el-input v-model="filters.partner" :placeholder="partner + '名称或编号'" :aria-label="partner + '名称或编号'" clearable />
    <el-select v-model="filters.examine" placeholder="审核状态" aria-label="审核状态" clearable>
      <el-option label="草稿" value="0" />
      <el-option label="已审核" value="1" />
    </el-select>
    <div class="actions">
      <el-button native-type="submit" :type="register ? 'primary' : 'default'" :loading="loading">查询</el-button>
      <el-button @click="reset">重置</el-button>
      <el-button :disabled="loading" @click="loadList()">刷新</el-button>
    </div>
  </form>
  <el-table :data="items" row-key="id" v-loading="loading" border :empty-text="listError ? '请重新查询' : '没有符合条件的' + label + '单'">
    <el-table-column prop="number" :label="label + '单编号'" min-width="212" />
    <el-table-column :prop="partnerKey + 'Name'" :label="partner" min-width="148" />
    <el-table-column prop="timeText" :label="label + (receipt ? '时间' : '日期')" :width="receipt ? 164 : 120" />
    <el-table-column prop="total" :label="'实际' + label + '金额'" align="right" width="130" />
    <el-table-column label="状态" width="164">
      <template #default="{row}">
        <el-tag :type="row.examine === 1 ? 'success' : 'info'">{{ row.examine === 1
          ? (row.nucleus === 2 ? '已审核 · 已核销' : row.nucleus === 1 ? '已审核 · 部分核销' : '已审核 · 待核销')
          : '待核对草稿' }}</el-tag>
      </template>
    </el-table-column>
    <el-table-column label="操作" width="112" fixed="right">
      <template #default="{row}">
        <el-button link type="primary" :disabled="busy || loading" @click="emit('open', row.id)">查看 / 处理</el-button>
      </template>
    </el-table-column>
  </el-table>
  <el-pagination layout="prev,pager,next,total" :current-page="page" :page-size="pageSize" :pager-count="5"
    :disabled="loading" :total="total" @current-change="loadList" />
</template>

<style scoped>
.workspace-heading, .toolbar, .file-actions, .actions { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.workspace-heading { justify-content: space-between; }
h2 { font-size: 17px; margin: 0 0 4px; }
p { margin: 0; font-size: 13px; color: var(--el-text-color-regular); }
.toolbar > .el-input { width: 202px; }
.toolbar > .el-select { width: 142px; }
.actions .el-button { margin-left: 0; }
.el-pagination { overflow-x: auto; }
@media (max-width: 700px) {
  .toolbar > .el-input { width: 100%; }
  .toolbar > .el-select { width: 100%; }
  .actions { display: grid; grid-template-columns: repeat(3, 1fr); width: 100%; }
}
</style>
