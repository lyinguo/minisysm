<template>
  <div class="template-page area">
    <el-tabs v-model="active" class="tabs" @tab-change="openPanel">
      <el-tab-pane name="business" label="业务模板">
        <BusinessTemplates
          ref="catalog" @add="handleAdd" @edit="editRow" @toggle="handleToggleStatus" @delete="handleDelete"
        />
      </el-tab-pane>
      <el-tab-pane name="uploaded" label="已上传的模板" lazy>
        <p class="archive-info">点击“编辑”选择关联业务。启用后，对应业务的导入窗口可下载这份模板。仅存档的文件不会在业务页面显示。</p>
        <div class="layout">
          <SearchPopover v-model="searchFrom" @search="handleSearch(1)" />
          <el-button-group>
            <el-button @click="handleAdd()">上传模板文件</el-button>
            <el-button @click="handleReload">刷新</el-button>
          </el-button-group>
        </div>
        <el-divider />

        <NormalTable
          height="420px"
          :tabdatacolumns="tableColumns"
          :tabdata="tablePageData"
          :taboperbtns="tableOperBtns"
          @update:tabdata="handlePageChange"
          @taboper-click="handleTableOperClick"
        >
          <!-- 自定义操作列插槽 -->
          <template #customercell="{ column, prop, row }">
            <template v-if="prop === 'operate'">
              <el-button-group>
                <el-button @click="handleDetail(row.id)" size="small">详情</el-button>
                <el-button @click="handleEdit(row.id)" size="small">编辑</el-button>
                <el-button
                  v-if="linkedBusiness(row.templateCode)"
                  @click="handleToggleStatus(row)"
                  :style="row.status === 1 ? 'color: #F56C6C;' : 'color: #67C23A;'"
                  size="small"
                  plain
                >
                  {{ row.status === 1 ? '停用' : '启用' }}
                </el-button>
                <el-button @click="handleDelete(row.id)" size="small">删除</el-button>
              </el-button-group>
            </template>
            <template v-else-if="prop === 'business'">
              {{ linkedBusiness(row.templateCode)?.name ?? '仅存档' }}
            </template>
            <template v-else-if="prop === 'saveType'">
              {{ getStorageTypeText(row.saveType) }}
            </template>
            <template v-else-if="prop === 'status'">
              <el-tag :type="row.status === 1 ? 'success' : 'info'">
                {{ getDataStatusText(row.status) }}
              </el-tag>
            </template>
            <template v-else>
              {{ row[prop] }}
            </template>
          </template>
        </NormalTable>
      </el-tab-pane>
    </el-tabs>

    <!-- 新增/编辑弹窗 -->
    <CreateDialog
      :visible="createDialogVisible"
      :source="source"
      :archive="active === 'uploaded'"
      :saving="saving"
      :failure="failure"
      :form-data="currentFormData"
      :mode="dialogMode"
      @save="handleSave"
      @cancel="handleDialogCancel"
      @examples="showExamples"
    />

    <!-- 详情弹窗 -->
    <DetailDialog
      v-model:visible="detailDialogVisible"
      :form-data="currentDetailData"
      @close="handleDetailClose"
      @examples="showExamples"
    />
  </div>
</template>

<script lang="ts" setup>
import { ref, shallowRef } from 'vue'
import { type BusinessTemplate, linkedBusiness } from './businessTemplates'
import { usePageRevisit } from '@/composables/usePageRevisit'
import BusinessTemplates from './BusinessTemplates.vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import NormalTable from '@/components/normaltable/NormalTable.vue'
import type { MyTableColumn, MyTableOperationsBtn, PageDTO } from '@/components/normaltable/type'
import CreateDialog from './CreateDialog.vue'
import DetailDialog from './DetailDialog.vue'
import SearchPopover from './SearchPopover.vue'
import {
  getTemplateList,
  getTemplateDetail,
  importTemplate,
  updateTemplate,
  deleteTemplate
} from '@/apis/sysmanage/import/index'
import type { PageRequest, ImportTemplateList, ImportTemplateForm } from '@/apis/sysmanage/import/type'

// 响应式数据
const active = ref('business')
const catalog = ref<InstanceType<typeof BusinessTemplates>>()
const source = shallowRef<BusinessTemplate>()
const saving = ref(false)
const failure = ref('')
function refresh() {
  catalog.value?.reload()
  if (active.value === 'uploaded') fetchMenuData()
}
usePageRevisit(refresh)
function showExamples() {
  handleDetailClose()
  handleDialogCancel()
  active.value = 'business'
}
function openPanel(name: string | number) {
  if (name === 'uploaded') fetchMenuData()
}
const createDialogVisible = ref(false) // 新增/编辑弹窗显示状态
const detailDialogVisible = ref(false) // 详情弹窗显示状态
const dialogMode = ref<'add' | 'edit'>('add')
const currentFormData = ref<ImportTemplateList>() // 当前编辑的表单数据
const currentDetailData = ref<ImportTemplateList>() // 当前详情的表单数据

// 搜索表单 - 根据接口字段结构调整
const searchFrom = ref<PageRequest>({
  templateName: '',
  saveType: '',
  status: undefined
})

// 表格分页数据
const tablePageData = ref<PageDTO<ImportTemplateList>>({
  rows: [],
  total: 0,
  pageIndex: 1,
  pageSize: 30
})

// 表格列配置 - 使用接口字段名
const tableColumns = ref<MyTableColumn[]>([
  { prop: 'templateName', label: '模板名称', 'min-width': '120px', align: 'center' },
  { prop: 'business', label: '关联业务', 'min-width': '116px', align: 'center' },
  { prop: 'status', label: '状态', 'min-width': '100px', align: 'center' },
  { prop: 'operate', label: '操作', width: 286, align: 'center', fixed: 'right' }
])

// 表格操作按钮配置
const tableOperBtns = ref<MyTableOperationsBtn[]>([
  { text: '详情', evtname: 'detail', attr: { size: 'small', type: 'primary' } },
  { text: '编辑', evtname: 'edit', attr: { size: 'small', type: 'primary' } },
  { text: '删除', evtname: 'delete', attr: { size: 'small', type: 'danger' } }
])

// 方法
const fetchMenuData = async () => {
  const params: PageRequest = {
    ...searchFrom.value,
    pageIndex: tablePageData.value.pageIndex,
    pageSize: tablePageData.value.pageSize
  }

  getTemplateList(
    params,
    (data) => {
      tablePageData.value.rows = data.rows || []
      tablePageData.value.total = data.total || 0
    },
    (error) => {
      ElMessage.error('获取数据失败: ' + (error as Error).message)
    }
  )
}

// 获取模板详情
const fetchTemplateDetail = async (id: string): Promise<ImportTemplateList | null> => {
  return new Promise((resolve) => {
    getTemplateDetail(
      id,
      (data) => {
        resolve(data)
      },
      (error) => {
        ElMessage.error('获取模板详情失败: ' + (error as Error).message)
        resolve(null)
      }
    )
  })
}

// 搜索方法
const handleSearch = (currentPage?: number): void => {
  if (currentPage) {
    tablePageData.value.pageIndex = currentPage
  }
  fetchMenuData()
}

// NormalTable 分页变化处理
const handlePageChange = (data: PageDTO<ImportTemplateList>): void => {
  tablePageData.value = data
  fetchMenuData()
}

// NormalTable 操作按钮点击处理
const handleTableOperClick = (index: number, row: ImportTemplateList, evtname: string): void => {
  switch (evtname) {
    case 'detail':
      handleDetail(row.id)
      break
    case 'edit':
      handleEdit(row.id)
      break
    case 'delete':
      handleDelete(row.id)
      break
    default:
      console.warn('未知的操作类型:', evtname)
  }
}

// 存储方式文本转换
const getStorageTypeText = (saveType: string): string => {
  const storageTypeMap: { [key: string]: string } = {
    local: '本地存储',
    cloud: '云存储',
    database: '数据库存储',
    filesystem: '文件系统'
  }
  return storageTypeMap[saveType] || '历史记录'
}

// 数据状态文本转换
const getDataStatusText = (status: number): string => {
  const dataStatusMap: { [key: number]: string } = {
    0: '已停用',
    1: '已启用'
  }
  return dataStatusMap[status] || '未知'
}

// 启用/停用模板 - 直接构建 FormData
const handleToggleStatus = (row: ImportTemplateList) => {
  if (!row.id) return
  const newStatus = row.status === 1 ? 0 : 1
  const confirmText = newStatus === 1 ? '启用' : '停用'

  ElMessageBox.confirm(`确定要${confirmText}“${row.templateName}”吗？${newStatus ? '业务页面将可选择下载。' : '业务页面将不再提供此模板。'}`, '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    if (!row.id) return
    // 直接构建 FormData
    const formData = new FormData()
    formData.append('status', newStatus.toString())

    updateTemplate(
      row.id,
      formData,
      () => {
        ElMessage.success(`${confirmText}成功`)
        refresh()
      },
      (error) => {
        ElMessage.error(`${confirmText}失败: ${(error as Error).message}`)
      }
    )
  }, () => {})
}

// 新增模板
const handleAdd = (template?: BusinessTemplate): void => {
  source.value = template
  failure.value = ''
  dialogMode.value = 'add'
  currentFormData.value = undefined
  createDialogVisible.value = true
}

function editRow(row: ImportTemplateList) {
  source.value = undefined
  failure.value = ''
  dialogMode.value = 'edit'
  currentFormData.value = row
  createDialogVisible.value = true
}

// 列表已包含编辑所需的字段。即使旧存储失效也允许更换文件。
function handleEdit(id?: string) {
  const row = tablePageData.value.rows?.find(item => item.id === id)
  if (row) editRow(row)
}

// 查看详情
const handleDetail = async (id?: string): Promise<void> => {
  if (!id) {
    ElMessage.warning('模板ID不存在')
    return
  }

  try {
    const templateDetail = await fetchTemplateDetail(id)

    if (templateDetail) {
      currentDetailData.value = { ...templateDetail }
      detailDialogVisible.value = true
    } else {
      ElMessage.warning('未找到模板信息')
    }
  } catch (error) {
    ElMessage.error('加载模板详情失败')
    console.error('Error loading template detail:', error)
  }
}

// 详情弹窗关闭处理
const handleDetailClose = (): void => {
  detailDialogVisible.value = false
  currentDetailData.value = undefined
}

async function handleSave(form: ImportTemplateForm) {
  if (saving.value) return
  const data = new FormData()
  data.append('templateName', form.templateName ?? '')
  data.append('businessType', form.businessType ?? 'archive')
  data.append('status', String(form.status ?? 0))
  data.append('remark', form.remark ?? '')
  if (form.file) data.append('file', form.file)
  saving.value = true
  failure.value = ''
  const done = () => {
    createDialogVisible.value = false
    const business = form.businessType !== 'archive'
    const label = business && form.status ? '已启用，可在对应业务的导入窗口下载' : '已保存，可在“已上传的模板”中管理'
    ElMessage.success(label)
    if (!business && active.value === 'business') {
      active.value = 'uploaded'
      handleSearch(1)
    } else refresh()
  }
  const fail = (error: Error) => {
    failure.value = error.message || '保存模板失败'
    ElMessage.error(failure.value)
  }
  try {
    if (dialogMode.value === 'add') await importTemplate(data, done, fail)
    else if (form.id) await updateTemplate(form.id, data, done, fail)
  } finally {
    saving.value = false
  }
}

const handleDelete = (id?: string) => {
  if (!id) return
  ElMessageBox.confirm('确定删除该模板文件吗？删除后无法恢复，已导入的业务资料不受影响。', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    deleteTemplate(
      id,
      () => {
        ElMessage.success('删除成功')
        refresh()
      },
      (error) => {
        ElMessage.error('删除失败: ' + (error as Error).message)
      }
    )
  }, () => {})
}

const handleReload = () => {
  fetchMenuData()
}

const handleDialogCancel = (): void => {
  createDialogVisible.value = false
  currentFormData.value = undefined
}

</script>

<style scoped>
.template-page { padding-top: 6px; }
.template-page :deep(.tabs > .el-tabs__header) { margin-block: 0 14px; }
.template-page :deep(.tabs > .el-tabs__header .el-tabs__nav-wrap) { padding-left: 0; }
.template-page :deep(.tabs > .el-tabs__header .el-tabs__item) { height: 46px; font-size: 15px; font-weight: 600; }
.template-page :deep(.tabs > .el-tabs__header .el-tabs__item.is-active) { background: transparent !important; }
.template-page :deep(.tabs > .el-tabs__header .el-tabs__nav-wrap::after) { height: 1px; }
.layout { gap: 12px; align-items: center; flex-wrap: wrap; }
.template-page .el-divider { margin: 14px 0; }
.archive-info { margin: 0 0 14px; line-height: 1.75; color: #52657c; }
</style>
