<template>
  <div class="operations">
    <el-button v-if="showAdd" type="primary" @click="openAddDialog">新增</el-button>
    <el-button v-if="showBatch && (canImport || canExport)" plain @click="openBatchDialog">{{ operationLabel }}</el-button>
    <el-button v-if="showRefresh" plain @click="emit('refresh')">刷新</el-button>
    <AddDialog v-if="showAdd" v-model:visible="addDialogVisible" />

    <el-dialog v-model="batchDialogVisible" :title="operationLabel" width="min(560px, 94vw)" destroy-on-close
      :show-close="!busy" :close-on-click-modal="!busy" :close-on-press-escape="!busy" @closed="resetImport">
      <div class="batch-content">
        <el-tabs v-model="activeTab" class="batch-tabs" :class="{ 'single-tab': !canImport || !canExport }">
          <el-tab-pane v-if="canImport" label="导入数据" name="import" :disabled="busy">
            <p v-if="importInstructions" class="instructions">{{ importInstructions }}</p>
            <p v-else-if="hasTemplate" class="instructions">下载模板后按表头填写，再选择 Excel 文件上传。请保留原表头。</p>
            <el-alert v-if="importError" :title="importError" type="error" :closable="false" show-icon />
            <div class="button-group">
              <el-button v-if="hasTemplate" class="download-btn" :disabled="busy" :loading="downloading" @click="downloadTemplate">下载模板</el-button>
              <el-upload ref="uploadRef" :auto-upload="false" :show-file-list="false" accept=".xlsx,.xls"
                :on-change="handleFileChange" :disabled="busy">
                <el-button type="primary" class="upload-btn" :disabled="busy" :loading="uploading">上传数据文件</el-button>
              </el-upload>
            </div>
            <div v-if="uploadedData.length" class="upload-preview">
              <p>共 {{ uploadedData.length }} 条，以下预览前 {{ Math.min(uploadedData.length, 5) }} 条</p>
              <el-table :data="uploadedData.slice(0, 5)" border>
                <el-table-column v-for="col in matchedColumns" :key="col.prop" :prop="col.prop" :label="col.label" :width="col.width" />
              </el-table>
              <div class="button-group">
                <el-button type="primary" @click="confirmImport">确认导入</el-button>
                <el-button @click="resetImport">取消</el-button>
              </div>
            </div>
          </el-tab-pane>
          <el-tab-pane v-if="canExport" label="导出数据" name="export" :disabled="busy">
            <p v-if="exportSimpleReportApi || exportDetailReportApi" class="instructions">
              {{ selectionError || '已选择 ' + selectedOrderIds.length + ' 张单据。' }}
            </p>
            <div class="button-group">
              <el-button v-if="canExportSimple" type="primary" :loading="exporting === 'simple'"
                :disabled="busy || !!(exportSimpleReportApi && selectionError)" @click="exportReport('simple')">导出简单报表</el-button>
              <el-button v-if="canExportDetail" plain :loading="exporting === 'detail'"
                :disabled="busy || !!(exportDetailReportApi && selectionError)" @click="exportReport('detail')">导出详细报表</el-button>
            </div>
          </el-tab-pane>
        </el-tabs>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage, type UploadFile, type UploadInstance } from 'element-plus'
import { downloadExportBlob } from '@/utils/reportMappers'
import AddDialog from './AddDialog.vue'

type Id = string | number
type DataRow = Record<string, unknown>
interface TableColumn {
  prop: string
  label: string
  type?: string
  width?: number | string
}

const props = withDefaults(defineProps<{
  showAdd?: boolean
  showBatch?: boolean
  showRefresh?: boolean
  exportData?: DataRow[]
  exportFileName?: string
  exportDetailData?: DataRow[]
  exportDetailFileName?: string
  tableColumns?: TableColumn[]
  templateFileName?: string
  importApi?: ((file: File) => Promise<unknown>) | null
  importTemplateApi?: (() => Promise<unknown>) | null
  importInstructions?: string
  exportSimpleReportApi?: ((ids: Id) => Promise<unknown>) | null
  selectedOrderIds?: Id[]
  exportDetailReportApi?: ((ids: Id[]) => Promise<unknown>) | null
}>(), {
  showAdd: true,
  showBatch: true,
  showRefresh: true,
  exportData: () => [],
  exportFileName: '数据导出',
  exportDetailData: () => [],
  exportDetailFileName: '详细报表导出',
  tableColumns: () => [],
  templateFileName: '数据导入模板',
  selectedOrderIds: () => []
})

const emit = defineEmits(['add', 'batch', 'refresh', 'export', 'export-detail', 'import-data'])
const addDialogVisible = ref(false)
const batchDialogVisible = ref(false)
const activeTab = ref<'import' | 'export'>('import')
const uploadRef = ref<UploadInstance>()
const uploadedData = ref<DataRow[]>([])
const matchedColumns = ref<TableColumn[]>([])
const uploading = ref(false)
const downloading = ref(false)
const exporting = ref<'simple' | 'detail'>()
const busy = computed(() => uploading.value || downloading.value || !!exporting.value)
const importError = ref('')
const columns = computed(() => props.tableColumns.filter(col => col.prop && col.label))
const hasTemplate = computed(() => !!props.importTemplateApi || columns.value.length > 0)
const canImport = computed(() => !!props.importApi || columns.value.length > 0)
const canExportSimple = computed(() => !!props.exportSimpleReportApi || props.exportData.length > 0)
const canExportDetail = computed(() => !!props.exportDetailReportApi || props.exportDetailData.length > 0)
const canExport = computed(() => canExportSimple.value || canExportDetail.value)
const operationLabel = computed(() => canImport.value
  ? (canExport.value ? '导入 / 导出' : props.importApi ? '导入订单' : '导入数据')
  : '导出数据')

function openAddDialog() {
  addDialogVisible.value = true
  emit('add')
}

function openBatchDialog() {
  resetImport()
  activeTab.value = canImport.value ? 'import' : 'export'
  batchDialogVisible.value = true
  emit('batch')
}

function resetImport() {
  importError.value = ''
  uploadedData.value = []
  matchedColumns.value = []
  uploadRef.value?.clearFiles()
}

function workbookName(name: string) {
  return /\.xlsx?$/i.test(name) ? name : name + '.xlsx'
}

async function downloadTemplate() {
  if (busy.value) return
  downloading.value = true
  try {
    const name = workbookName(props.templateFileName)
    if (props.importTemplateApi) {
      downloadExportBlob(await props.importTemplateApi(), name)
    } else {
      const { utils, writeFileXLSX } = await import('xlsx')
      const book = utils.book_new()
      const sheet = utils.aoa_to_sheet([columns.value.map(col => col.label)])
      sheet['!cols'] = columns.value.map(col => ({ wch: Math.max(parseInt(String(col.width), 10) / 8 || 15, 10) }))
      utils.book_append_sheet(book, sheet, '数据导入模板')
      writeFileXLSX(book, name)
    }
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '模板下载失败，请重试')
  } finally {
    downloading.value = false
  }
}

async function handleFileChange(file: UploadFile) {
  if (busy.value) return
  resetImport()
  const raw = file.raw
  if (!raw?.size || !/\.xlsx?$/i.test(raw.name)) {
    importError.value = '请选择非空的 .xlsx 或 .xls 文件'
    return
  }
  uploading.value = true
  try {
    if (props.importApi) {
      const result = await props.importApi(raw)
      emit('import-data', { success: true, result, file: raw })
      batchDialogVisible.value = false
    } else {
      const { read, utils } = await import('xlsx')
      const book = read(await raw.arrayBuffer(), { type: 'array' })
      const firstSheet = book.Sheets[book.SheetNames[0]]
      if (!firstSheet) throw new Error('请在工作表中填写数据')
      const [header, ...rows] = utils.sheet_to_json<unknown[]>(firstSheet, { header: 1 })
      if (!header || !rows.length) throw new Error('请保留表头并填写至少一行数据')
      const indexes = header.map(value => String(value ?? '').trim())
      const matched = columns.value.map(col => ({ col, index: indexes.indexOf(col.label.trim()) }))
        .filter(item => item.index >= 0)
      if (!matched.length) throw new Error('请核对表头是否与模板一致')
      matchedColumns.value = matched.map(item => item.col)
      uploadedData.value = rows.filter(row => matched.some(({ index }) => String(row[index] ?? '').trim()))
        .map(row => Object.fromEntries(matched.map(({ col, index }) => [col.prop, row[index]])))
      if (!uploadedData.value.length) throw new Error('请在模板对应列中填写数据')
    }
  } catch (error) {
    importError.value = error instanceof Error ? error.message : '导入失败，请重新选择文件'
    if (props.importApi) emit('import-data', { success: false, error, file: raw })
  } finally {
    uploading.value = false
  }
}

function confirmImport() {
  if (!uploadedData.value.length) return
  emit('import-data', uploadedData.value)
  batchDialogVisible.value = false
}

const selectionError = computed(() => {
  const ids = props.selectedOrderIds.map(id => String(id ?? '').trim())
  if (!ids.length) return '请关闭窗口，先在列表勾选要导出的单据。'
  if (ids.length > 200) return '每次最多导出 200 张单据，请减少勾选数量。'
  if (ids.some(id => !id || id === '0' || id.includes(',')) || new Set(ids).size !== ids.length)
    return '所选单据缺少有效标识或存在重复，请刷新列表后重新勾选。'
  return ''
})

function reportName(response: unknown, fallback: string) {
  const headers = (response as { headers?: Record<string, string> } | null)?.headers
  const disposition = headers?.['content-disposition'] || headers?.['Content-Disposition'] || ''
  const encoded = disposition.match(/filename\*\s*=\s*UTF-8'[^']*'([^;]+)/i)
  const plain = disposition.match(/filename\s*=\s*"?([^";]+)/i)
  const name = (encoded || plain)?.[1]?.trim()
  if (name) {
    try {
      const decoded = decodeURIComponent(name)
      if (/^[^/\\\r\n]+\.xlsx?$/i.test(decoded)) return decoded
    } catch { /* Malformed HTTP header, keep the configured workbook name. */ }
  }
  return workbookName(fallback)
}

async function exportReport(kind: 'simple' | 'detail') {
  if (busy.value) return
  const detail = kind === 'detail'
  const api = detail ? props.exportDetailReportApi : props.exportSimpleReportApi
  const rows = detail ? props.exportDetailData : props.exportData
  const filename = detail ? props.exportDetailFileName : props.exportFileName
  if (api ? selectionError.value : !rows.length) return
  exporting.value = kind
  try {
    if (api) {
      // Simple reports take a single comma-separated query parameter. Detail exports take an ID array.
      const ids = props.selectedOrderIds.map(id => typeof id === 'string' ? id.trim() : id)
      const response = detail
        ? await props.exportDetailReportApi!(ids)
        : await props.exportSimpleReportApi!(ids.join(','))
      downloadExportBlob(response, reportName(response, filename))
    } else {
      const { utils, writeFileXLSX } = await import('xlsx')
      const book = utils.book_new()
      utils.book_append_sheet(book, utils.json_to_sheet(rows), 'Data')
      writeFileXLSX(book, workbookName(filename))
    }
    emit(detail ? 'export-detail' : 'export')
    ElMessage.success('导出成功')
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '导出失败，请重试')
  } finally {
    exporting.value = undefined
  }
}
</script>

<style scoped>
.operations, .button-group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}
.operations > .el-button, .button-group .el-button { margin: 0; }
.button-group { margin-top: 16px; }
.single-tab :deep(.el-tabs__header) { display: none; }
.instructions, .upload-preview {
  font-size: 14px;
  line-height: 1.7;
  color: var(--el-text-color-regular);
  margin: 0 0 12px;
}
.upload-preview { margin-top: 18px; }
</style>
