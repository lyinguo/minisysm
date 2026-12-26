<template>
  <div class="sys-area">
    <!-- 操作按钮区域 -->
    <div class="operation-bar">
      <div class="operation-left" role="search">
        <el-input v-model="searchForm.name" aria-label="搜索客户名称" placeholder="搜索客户名称" clearable style="width:220px" @keyup.enter="handleSearch" />
        <el-button type="primary" :icon="Search" @click="handleSearch">查询</el-button>
        <el-button :icon="RefreshLeft" @click="handleResetSearch">重置</el-button>
        <el-checkbox v-model="searchForm.ownershipPending" @change="handleSearch">仅看归属异常</el-checkbox>
        <div class="dropdown-menu">
          <el-button class="dropdown-button" :aria-expanded="dropdownVisible" @click="dropdownVisible = !dropdownVisible">更多筛选</el-button>
          <div v-if="dropdownVisible" class="dropdown-content" @click.stop>
            <!-- 搜索表单 -->
            <div class="search-form">
              <div class="form-row">
                <el-input
                  v-model="searchForm.name"
                  placeholder="请输入客户名称"
                  clearable
                  size="large"
                  class="form-input"
                />
                <el-input
                  v-model="searchForm.code"
                  placeholder="请输入客户编号"
                  clearable
                  size="large"
                  class="form-input"
                />
              </div>
              <div class="form-row">
                <el-select
                  v-model="searchForm.category"
                  placeholder="请选择客户类别"
                  clearable
                  size="large"
                  class="form-select"
                >
                  <el-option v-for="item in choices.crCategory" :key="item" :label="item" :value="item" />
                </el-select>
                <el-select
                  v-model="searchForm.level"
                  placeholder="请选择客户等级"
                  clearable
                  size="large"
                  class="form-select"
                >
                  <el-option v-for="item in choices.crGrade" :key="item" :label="item" :value="item" />
                </el-select>
              </div>
              <div class="form-row">
                <el-input
                  v-model="searchForm.contactPerson"
                  placeholder="请输入联系人"
                  clearable
                  size="large"
                  class="form-input"
                />
                <el-input
                  v-model="searchForm.phone"
                  placeholder="请输入联系电话"
                  clearable
                  size="large"
                  class="form-input"
                />
              </div>
              <div class="form-row">
                <OwnershipFields
                  v-model:organization="searchForm.organization" v-model:owner-user="searchForm.ownerUser"
                  :directory="directory" :error="directoryError" :loading="loadingDirectory" filtering @retry="reloadDirectory"
                  style="width: 100%"
                />
              </div>
              <div class="form-row">
                <el-input
                  v-model="searchForm.remark"
                  placeholder="请输入备注信息"
                  clearable
                  size="large"
                  class="form-input"
                />
              </div>
              <div class="form-row search-button-row">
                <el-button type="primary" :icon="Search" @click="handleSearch">查询客户</el-button>
                <el-button @click="handleResetSearch">重置</el-button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="operation-right">
        <el-button type="primary" @click="handleAdd" class="action-btn">
          <el-icon><Plus /></el-icon>
          新增
        </el-button>
        <el-button @click="handleBatch" class="action-btn">
          <el-icon><Collection /></el-icon>
          导入 / 导出
        </el-button>
        <el-button @click="handleRefresh" class="action-btn">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </div>

    <el-alert v-if="taskId" type="info" :closable="false">
      当前仅显示任务关联的客户 · 档案 ID {{ taskId }}
      <el-button link type="primary" @click="handleResetSearch">查看全部客户</el-button>
    </el-alert>
    <el-divider class="custom-divider" />

    <!-- 主内容区域：表格 -->
    <div class="main-content">
      <!-- 数据表格 -->
      <div class="table-section">
        <!-- 表格容器 -->
        <div class="table-container">
          <el-alert v-if="directoryError" type="warning" :closable="false">
            {{ directoryError }}
            <el-button link type="primary" @click="reloadDirectory">重新加载</el-button>
          </el-alert>
          <NormalTable
            v-loading="loadingDetail || loadingList"
            :tabdata="tablePageData"
            :tabdatacolumns="tabdatacolumns"
            :istabmultiple="true"
            @selection-change="handleSelectionChange"
            @update:tabdata="handlePageChange"
            :tabattr="tableAttr"
          >
            <template #customercell="{ prop, row }">
              <template v-if="prop === 'organization'">
                <span v-if="!directory">{{ loadingDirectory ? '加载中…' : '暂不可用' }}</span>
                <span v-else :class="{ 'pending-owner': !directory.paths.has(row.organization) }">
                  {{ departmentLabel(directory, row.organization) }}
                </span>
              </template>
              <template v-else-if="prop === 'ownerUser'">
                <span v-if="!directory">{{ loadingDirectory ? '加载中…' : '暂不可用' }}</span>
                <template v-else-if="directory.matches(row.organization, row.ownerUser)">
                  {{ ownerLabel(directory, row.organization, row.ownerUser) }}
                </template>
                <el-button v-else-if="row.id" link class="pending-owner" @click="handleView(row)">
                  {{ ownerLabel(directory, row.organization, row.ownerUser) }}
                  · 去分配
                </el-button>
              </template>
              <template v-else-if="prop === 'operate' && row.id">
                <el-button size="small" type="primary" plain @click="handleView(row)">编辑</el-button>
                <el-button size="small" type="danger" plain @click="handleDelete(row)">删除</el-button>
              </template>
              <template v-else>{{ row[prop] }}</template>
            </template>
          </NormalTable>
        </div>
      </div>
    </div>
  </div>

  <!-- 客户编辑对话框 -->
  <el-dialog
    v-model="dialogVisible"
    :title="dialogType === 'add' ? '新增客户' : '编辑客户资料'"
    width="min(800px, 94vw)"
    :before-close="handleDialogClose"
  >
    <el-tabs v-model="activeTab" type="card">
      <!-- 基础信息标签页 -->
      <el-tab-pane label="基础资料" name="basic">
        <div class="form-content">
          <div class="form-grid">
            <div class="form-item">
              <label class="required">客户名称</label>
              <el-input v-model="customerForm.name" placeholder="请输入客户名称" />
            </div>
            <div class="form-item">
              <label :class="{ required: dialogType === 'edit' }">客户编号</label>
              <div v-if="dialogType === 'add'" class="automatic-code">
                <strong>保存后自动生成</strong>
                <span>KH + 日期 + 6 位流水号</span>
              </div>
              <el-input v-else v-model="customerForm.code" placeholder="请输入客户编号" maxlength="32" />
            </div>
          </div>
          <el-alert v-if="originalWarning" type="warning" :closable="false" :title="originalWarning" />
          <OwnershipFields
            v-model:organization="customerForm.organization" v-model:owner-user="customerForm.ownerUser"
            :directory="directory" :error="directoryError" :loading="loadingDirectory" @retry="reloadDirectory"
          />
          <div class="form-grid">
            <div class="form-item">
              <label>客户类别</label>
              <el-select v-model="customerForm.category" placeholder="请选择客户类别">
                <el-option v-for="item in choices.crCategory" :key="item" :label="item" :value="item" />
              </el-select>
            </div>
            <div class="form-item">
              <label>客户等级</label>
              <el-select v-model="customerForm.level" placeholder="请选择客户等级">
                <el-option v-for="item in choices.crGrade" :key="item" :label="item" :value="item" />
              </el-select>
            </div>
          </div>
          <div class="form-grid">
            <div class="form-item">
              <label>开户银行</label>
              <el-input v-model="customerForm.bank" placeholder="请输入开户银行" />
            </div>
            <div class="form-item">
              <label>银行账号</label>
              <el-input v-model="customerForm.bankAccount" placeholder="请输入银行账号" />
            </div>
          </div>
          <div class="form-grid">
            <div class="form-item">
              <label>纳税号码</label>
              <el-input v-model="customerForm.taxNumber" placeholder="请输入纳税人识别号" />
            </div>
            <div class="form-item">
              <label>备注信息</label>
              <el-input
                v-model="customerForm.remark"
                placeholder="请输入备注信息"
                type="textarea"
                :rows="2"
              />
            </div>
          </div>
        </div>
      </el-tab-pane>

      <!-- 联系资料标签页 -->
      <el-tab-pane label="联系资料" name="contact">
        <div class="form-content">
          <div class="contact-section">
            <div class="section-header">
              <span>联系人信息</span>
            </div>
            <div class="contact-table-container">
              <NormalTable
                :tabdata="{ rows: contactList, total: contactList.length, pageIndex: 1, pageSize: 10 }"
                :tabdatacolumns="contactTableColumns"
                :taboperbtns="contactTableOperBtns"
                :istabmultiple="false"
                @taboper-click="handleContactTableOperClick"
                :tabattr="{
                  'header-cell-style': {
                    textAlign: 'center',
                    backgroundColor: '#f5f7fa',
                    fontWeight: 600
                  },
                  'cell-style': {
                    textAlign: 'center',
                    padding: '12px 0'
                  }
                }"
              >
                <template #header>
                  <el-button size="small" type="primary" icon="Plus" @click="handleAddContact">
                    新增
                  </el-button>
                </template>
              </NormalTable>
              <div v-if="contactList.length === 0" class="no-data">暂无数据</div>
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <template #footer>
      <div style="display: flex; justify-content: flex-end; gap: 10px">
        <el-button @click="handleDialogClose">取消</el-button>
        <el-button type="primary" :loading="saveLoading" :disabled="!directory || loadingDirectory" @click="handleSave">保存</el-button>
      </div>
    </template>
  </el-dialog>

  <!-- 联系资料编辑对话框 -->
  <el-dialog
    v-model="contactDialogVisible"
    title="联系资料"
    width="600px"
    @close="handleContactDialogClose"
  >
    <div class="contact-form-content">
      <!-- 主联系人开关 -->
      <div style="margin-bottom: 20px">
        <el-switch
          v-model="contactForm.isMain"
          active-text="主联系人"
          @change="handleMainContactChange"
        />
      </div>

      <!-- 垂直排列的表单项 -->
      <div class="form-item">
        <label class="required">联系人员</label>
        <el-input v-model="contactForm.name" placeholder="请输入联系人员" />
      </div>

      <div class="form-item">
        <label class="required">联系号码</label>
        <el-input v-model="contactForm.phone" placeholder="请输入联系号码" />
      </div>

      <div class="form-item">
        <label>联系地址</label>
        <el-input v-model="contactForm.address" placeholder="请输入联系地址" />
      </div>

      <div class="form-item">
        <label>备注信息</label>
        <el-input v-model="contactForm.remark" placeholder="请输入备注信息" />
      </div>
    </div>

    <template #footer>
      <div style="display: flex; justify-content: flex-end; gap: 10px">
        <el-button @click="handleContactDialogClose">取消</el-button>
        <el-button type="primary" @click="handleSaveContact">保存</el-button>
      </div>
    </template>
  </el-dialog>

  <!-- 批量操作对话框 -->
  <el-dialog
    v-model="batchDialogVisible"
    title="客户导入与导出"
    width="min(680px, 94vw)"
    @close="handleBatchDialogClose"
    :close-on-click-modal="false"
    :close-on-press-escape="false"
  >
    <el-tabs v-model="batchActiveTab" class="batch-tabs">
      <!-- 导入数据标签页 -->
      <el-tab-pane label="导入数据" name="import">
        <div class="import-content">
          <ol class="import-instructions">
            <li>本批客户共用下方所选的跟进人。不同跟进人的客户请分批导入。</li>
            <li>您需要下载数据模板后使用Excel录入数据。</li>
            <li>录入数据时，请勿修改首行数据标题以及排序。</li>
            <li>客户名称必填。客户编号留空会自动生成，已有编号可保留，不能重复。</li>
            <li>编号、电话和银行账号请用文本格式。每次最多 500 条。</li>
            <li>导入遇到无效行或已有编号时整批取消，不会覆盖已有客户。</li>
            <li>点击下方上传模板，选择您编辑好的模板文件即可。</li>
          </ol>
          <OwnershipFields
            v-model:organization="batchOwner.organization" v-model:owner-user="batchOwner.ownerUser"
            :directory="directory" :error="directoryError" :loading="loadingDirectory" @retry="reloadDirectory"
          />
          <ImportTemplatePicker v-if="batchDialogVisible && batchActiveTab === 'import'" business="customer">
            <el-button type="primary" @click="handleUploadTemplate">上传模板</el-button>
          </ImportTemplatePicker>
        </div>
      </el-tab-pane>

      <!-- 导出数据标签页 -->
      <el-tab-pane label="导出数据" name="export">
        <CustomerExportPanel
          v-if="batchDialogVisible && batchActiveTab === 'export'"
          :rows="tablePageData.rows ?? []"
          :selected="selectedCustomers"
          :directory="directory"
          :loading="loadingDirectory || loadingList"
          :failed="listFailed"
          @close="handleBatchDialogClose"
          @retry="handleRefresh"
        />
      </el-tab-pane>
    </el-tabs>
  </el-dialog>
</template>

<script setup lang="ts">
import { useBusinessChoices } from '@/composables/useBusinessSettings'
const choices = useBusinessChoices()
import { taskPartner } from '@/utils/taskPartner'
import { useRoute } from 'vue-router'
import { usePageRevisit } from '@/composables/usePageRevisit'
import '../styles/common-styles.css'
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import OwnershipFields from './OwnershipFields.vue'
import CustomerExportPanel from './CustomerExportPanel.vue'
import { departmentLabel, ownerLabel } from './ownership'
import { useOwnershipDirectory } from './useOwnershipDirectory'
import { Search, Plus, Collection, Refresh, RefreshLeft } from '@element-plus/icons-vue'
import NormalTable from '@/components/normaltable/NormalTable.vue'
import {
  type PageDTO,
  createPageDTO,
  type MyTableColumn,
  type MyTableOperationsBtn
} from '@/components/normaltable/type'
import { CustomerAPI, type CustomerQuery } from '@/apis/basicdata/customer'
import ImportTemplatePicker from '@/views/sysmanage/import/ImportTemplatePicker.vue'
import { parseCustomerWorkbook } from '@/utils/customerWorkbook'

// 接口定义 - 本地使用的Customer类型（与API返回的Customer不同）
interface Customer {
  id: string
  name: string
  code: string
  category: string
  level: string
  organization: string
  ownerUser: string
  py?: string
  balance?: number
  bank?: string
  bankAccount?: string
  taxNumber?: string
  remark?: string
}

interface Contact {
  id: string
  name: string
  phone: string
  email?: string
  address: string
  remark?: string
  isMain: boolean
}

// 响应式数据
const dropdownVisible = ref(false)
const { directory, loadingDirectory, directoryError, loadDirectory, reloadDirectory } = useOwnershipDirectory()
const loadingList = ref(false)
const listFailed = ref(false)
const batchOwner = reactive({ organization: '', ownerUser: '' })
const originalOwner = ref<{ organization: string; ownerUser: string } | null>(null)
const originalWarning = computed(() => {
  const original = originalOwner.value
  const options = directory.value
  if (!original || !options || options.matches(original.organization, original.ownerUser)) return ''
  const organization = options.paths.get(original.organization) || original.organization || '未填写'
  const user = options.users.get(original.ownerUser)
  const department = user && options.paths.get(user.frame)
  return `原归属异常。原组织「${organization}」，原用户「${user?.label || original.ownerUser || '未填写'}」` +
    (department ? `（现属${department}）` : '') + '。请确认负责团队后保存。'
})

// 安全数据访问函数
function safeGet<T>(obj: any, path: string | string[], defaultValue: T): T {
  try {
    if (!obj || typeof obj !== 'object') return defaultValue;
    
    const keys = Array.isArray(path) ? path : path.split('.');
    let result: any = obj;
    
    for (const key of keys) {
      // 处理数组索引访问
      const arrayMatch = key.match(/^(\w+)\[(\d+)\]$/);
      if (arrayMatch) {
        const arrayName = arrayMatch[1];
        const index = parseInt(arrayMatch[2], 10);
        
        if (!Array.isArray(result[arrayName]) || index < 0 || index >= result[arrayName].length) {
          return defaultValue;
        }
        result = result[arrayName][index];
      } else {
        if (result === null || result === undefined || !Object.prototype.hasOwnProperty.call(result, key)) {
          return defaultValue;
        }
        result = result[key];
      }
    }
    
    return result !== undefined ? result : defaultValue;
  } catch (error) {
    console.error('安全属性访问错误:', error);
    return defaultValue;
  }
}

// 安全解析JSON
function safeParseJSON<T>(jsonString: string | null | undefined, defaultValue: T): T {
  if (!jsonString || typeof jsonString !== 'string') return defaultValue;
  
  try {
    const parsed = JSON.parse(jsonString);
    return parsed === null ? defaultValue : parsed;
  } catch (error) {
    console.error('JSON解析错误:', error, '\n输入内容:', jsonString);
    return defaultValue;
  }
}

const dialogVisible = ref(false)
const batchDialogVisible = ref(false)
const activeTab = ref('basic')
const batchActiveTab = ref('import')
const dialogType = ref<'add' | 'edit'>('add')
const currentCustomerId = ref('')
const selectedCustomers = ref<Customer[]>([])
// 新增加载状态，提高用户体验
const loadingDetail = ref(false)
const saveLoading = ref(false)

// 分页数据
const tablePageData = ref<PageDTO<Customer>>(createPageDTO({ pageSize: 20 }))

// 表格列配置
const tabdatacolumns: MyTableColumn[] = [
  { prop: 'name', label: '客户名称', width: 180 },
  { prop: 'code', label: '客户编号', width: 184 },
  { prop: 'organization', label: '所属组织（负责部门）', 'min-width': 190 },
  { prop: 'ownerUser', label: '所属用户（跟进人）', 'min-width': 185 },
  { prop: 'category', label: '客户类别', width: 100 },
  { prop: 'level', label: '客户等级', width: 100 },
  { prop: 'remark', label: '备注信息', 'min-width': 95 },
  { prop: 'operate', label: '相关操作', width: 150, fixed: 'right' }
]

// 表格属性配置
const tableAttr = reactive({
  'header-cell-style': {
    textAlign: 'center',
    backgroundColor: '#f5f7fa',
    fontWeight: 600
  },
  'cell-style': {
    textAlign: 'center',
    padding: '12px 0'
  }
})

// 搜索表单
const searchForm = reactive({
  name: '',
  code: '',
  category: '',
  level: '',
  contactPerson: '',
  phone: '',
  organization: '', ownerUser: '', ownershipPending: false,
  remark: ''
})

// 客户表单
const customerForm = reactive<Partial<Customer>>({
  name: '',
  code: '',
  organization: '',
  ownerUser: '',
  category: choices.value.crCategory[0],
  level: choices.value.crGrade[0],
  bank: '',
  bankAccount: '',
  taxNumber: '',
  remark: ''
})

// 联系人列表
const contactList = ref<Contact[]>([
  {
    id: Date.now().toString(),
    name: '',
    phone: '',
    address: '',
    remark: '',
    isMain: true
  }
])

// 联系资料编辑弹窗相关
const contactDialogVisible = ref(false)
const contactDialogType = ref<'add' | 'edit'>('add')
const currentContactIndex = ref(-1)
const contactForm = reactive<Partial<Contact>>({
  name: '',
  phone: '',
  address: '',
  remark: '',
  isMain: false
})

// 联系人表格列配置
const contactTableColumns = ref<MyTableColumn[]>([
  { prop: 'name', label: '联系人员', width: 150 },
  { prop: 'phone', label: '联系号码', width: 150 },
  { prop: 'address', label: '联系地址', width: 200 },
  { prop: 'remark', label: '备注信息', width: 200 },
  {
    prop: 'operate',
    label: '相关操作',
    width: 180,
    fixed: 'right'
  }
])

// 联系人表格操作按钮
const contactTableOperBtns = ref<MyTableOperationsBtn[]>([
  {
    text: '编辑',
    attr: {
      size: 'small',
      type: 'primary',
      style: {
        backgroundColor: 'white',
        color: '#409eff',
        borderColor: '#dcdfe6',
        marginRight: '4px'
      }
    },
    evtname: 'detail'
  },
  {
    text: '删除',
    attr: {
      size: 'small',
      type: 'danger',
      style: {
        backgroundColor: 'white',
        color: '#f56c6c',
        borderColor: '#dcdfe6'
      }
    },
    evtname: 'delete'
  }
])

function reloadPage() {
  void loadDirectory()
  void loadCustomerList()
}
const route = useRoute()
const taskId = ref('')
function enterPage() {
  taskId.value = typeof route?.query?.partnerId === 'string' ? route.query.partnerId : ''
  if (taskId.value && typeof route.query.number === 'string') {
    void loadDirectory()
    selectedCustomers.value = []
    tablePageData.value.rows = []
    resetSearch(route.query.number)
  } else reloadPage()
}
usePageRevisit(enterPage)
onMounted(() => {
  enterPage()
  document.addEventListener('click', handleDocumentClick)
})

let listRequest = 0
async function loadCustomerList() {
  const version = ++listRequest
  loadingList.value = true
  try {
    const { pageIndex, pageSize } = tablePageData.value
    const query: CustomerQuery = {
      pageIndex, pageSize,
      name: searchForm.name?.trim() || undefined,
      number: searchForm.code?.trim() || undefined,
      category: searchForm.category || undefined,
      level: searchForm.level || undefined,
      contactPerson: searchForm.contactPerson?.trim() || undefined,
      contactPhone: searchForm.phone?.trim() || undefined,
      frame: searchForm.organization || undefined,
      user: searchForm.ownerUser || undefined,
      ownershipPending: searchForm.ownershipPending || undefined,
      data: searchForm.remark?.trim() || undefined
    }
    const data = taskId.value
      ? await taskPartner(taskId.value, pageIndex => CustomerAPI.getCustomerList({ ...query, pageIndex }), () => version === listRequest)
      : (await CustomerAPI.getCustomerList(query)).data
    if (version !== listRequest) return
    if (!data) throw new Error('未收到客户列表，请刷新重试')
    const total = Number(data.total)
    const lastPage = Math.max(1, Math.ceil(total / pageSize))
    if (pageIndex > lastPage) {
      tablePageData.value.pageIndex = lastPage
      return void loadCustomerList()
    }
    tablePageData.value = {
      pageIndex, pageSize, total, pages: lastPage,
      rows: data.rows.map(row => ({
        id: row.id, name: row.name, code: row.number, category: row.category ?? '',
        level: row.level ?? '', organization: row.organization ?? '', ownerUser: row.owner_user ?? '',
        remark: row.remark ?? ''
      }))
    }
    listFailed.value = false
  } catch (error) {
    if (version !== listRequest) return
    listFailed.value = true
    ElMessage.error(error instanceof Error ? error.message : '加载客户列表失败')
  } finally {
    if (version === listRequest) loadingList.value = false
  }
}

onUnmounted(() => {
  document.removeEventListener('click', handleDocumentClick)
})

// 事件处理函数
function handleDocumentClick(event: MouseEvent) {
  const target = event.target as HTMLElement
  if (!target.closest('.dropdown-menu, .customer-owner-options')) {
    dropdownVisible.value = false
  }
}

function handleSearch() {
  taskId.value = ''
  tablePageData.value.pageIndex = 1
  dropdownVisible.value = false
  loadCustomerList()
}

function handleResetSearch() {
  taskId.value = ''
  resetSearch('')
}
function resetSearch(code: string) {
  dropdownVisible.value = false
  Object.assign(searchForm, {
    name: '',
    code,
    category: '',
    level: '',
    contactPerson: '',
    phone: '',
    organization: '', ownerUser: '', ownershipPending: false,
    remark: ''
  })
  tablePageData.value.pageIndex = 1
  loadCustomerList()
}

// 处理选中项变化
const handleSelectionChange = (val: Customer[]) => {
  selectedCustomers.value = val
}

// 分页处理函数
const handlePageChange = (data: PageDTO<Customer>) => {
  tablePageData.value = data
  loadCustomerList()
}

function handleAdd() {
  originalOwner.value = null
  dialogType.value = 'add'
  currentCustomerId.value = ''
  Object.assign(customerForm, {
    name: '',
    code: '',
    py: '',
    organization: directory.value?.me?.frame || '',
    ownerUser: directory.value?.me?.id || '',
    category: choices.value.crCategory[0],
    level: choices.value.crGrade[0],
    bank: '',
    bankAccount: '',
    taxNumber: '',
    remark: ''
  })
  // 初始化为空数组，不显示空联系人
  contactList.value = []
  activeTab.value = 'basic'
  dialogVisible.value = true
}

async function handleView(row: Customer) {
  if (loadingDetail.value) return
  if (!directory.value || loadingDirectory.value) {
    ElMessage.warning('请先加载组织和用户资料，再编辑客户')
    return
  }
  try {
    // 确保row.id存在
    if (!safeGet(row, 'id', '')) {
      ElMessage.error('无效的客户数据')
      return
    }
    
    // 新增加载状态
    loadingDetail.value = true
    const response = await CustomerAPI.getCustomerDetail(row.id)
    
    // 确保response是有效的JSON对象
    const safeResponse = typeof response === 'string' ? safeParseJSON(response, {}) : response;
    
    const detailCode = safeGet(safeResponse, 'code', -1) as number;
    const detailData = safeGet(safeResponse, 'data', null);
    if (detailCode === 10000 && detailData) {
      dialogType.value = 'edit'
      currentCustomerId.value = safeGet(row, 'id', '')
      const customer = detailData as any
      
      const organization = String(customer.organization ?? '')
      const ownerUser = String(customer.owner_user ?? '')
      originalOwner.value = { organization, ownerUser }
      Object.assign(customerForm, {
        name: safeGet(customer, 'name', ''),
        code: safeGet(customer, 'number', ''),
        py: customer.py || '',
        organization: directory.value?.paths.has(organization) ? organization : '',
        ownerUser: directory.value?.matches(organization, ownerUser) ? ownerUser : '',
        category: safeGet(customer, 'category', '常规类别'),
        level: safeGet(customer, 'level', '常规等级'),
        bank: safeGet(customer, 'bank_name', ''),
        bankAccount: safeGet(customer, 'bank_account', ''),
        taxNumber: safeGet(customer, 'tax_number', ''),
        remark: safeGet(customer, 'remark', '')
      })
      
      // 安全加载联系人数据，确保contacts是数组
      const contacts = safeGet(customer, 'contacts', []);
      contactList.value = Array.isArray(contacts) ? contacts.map((contact: any): Contact => ({
        ...contact,
        id: safeGet(contact, 'id', ''),
        name: safeGet(contact, 'name', ''),
        phone: safeGet(contact, 'phone', ''),
        email: safeGet(contact, 'email', ''),
        address: safeGet(contact, 'address', ''),
        remark: safeGet(contact, 'remark', ''),
        isMain: safeGet(contact, 'isMain', false)
      })) : [];
      
      activeTab.value = 'basic'
      dialogVisible.value = true
    } else {
      ElMessage.error(safeGet(safeResponse, 'message', '获取客户详情失败'))
    }
  } catch (error) {
    console.error('获取客户详情失败:', error)
    let errorMessage = '获取客户详情失败';
    
    if (error instanceof Error) {
      if (error.name === 'TypeError' || error.name === 'SyntaxError') {
        errorMessage = '数据格式错误，请联系管理员';
      } else if (error.message.includes('timeout')) {
        errorMessage = '请求超时，请稍后重试';
      }
    }
    
    ElMessage.error(errorMessage)
  } finally {
    // 无论成功失败都要重置加载状态
    loadingDetail.value = false
  }
}

async function handleDelete(row: Customer) {
  try {
    // 确保ID存在
    const customerId = safeGet(row, 'id', '')
    if (!customerId) {
      ElMessage.error('无效的客户数据')
      return
    }
    
    // 增加二次确认
    await ElMessageBox.confirm(
      `确定要删除客户「${safeGet(row, 'name', '')}」吗？此操作不可撤销。`,
      '删除确认',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
    
    const response = await CustomerAPI.deleteCustomer(customerId)
    
    // 安全检查响应
    if ((safeGet(response, 'code', -1) as number) === 10000) {
      ElMessage.success('删除成功')
      loadCustomerList() // 重新加载列表
    } else {
      ElMessage.error(safeGet(response, 'message', '删除失败'))
    }
  } catch (error) {
    // 处理用户取消操作和其他错误
    if (error !== 'cancel') {
      console.error('删除客户失败:', error)
      ElMessage.error(error instanceof Error ? error.message : '删除失败，请稍后重试')
    }
  }
}

function handleAddContact() {
  contactDialogType.value = 'add'
  currentContactIndex.value = -1
  Object.assign(contactForm, {
    name: '',
    phone: '',
    address: '',
    remark: '',
    isMain: false // 默认不设为主联系人
  })
  contactDialogVisible.value = true
}

function handleContactTableOperClick(index: number, row: Contact, evtname: string) {
  if (evtname === 'add') {
    handleAddContact()
  } else if (evtname === 'detail') {
    handleEditContact(index, row)
  } else if (evtname === 'delete') {
    handleDeleteContact(index)
  }
}

function handleEditContact(index: number, row: Contact) {
  contactDialogType.value = 'edit'
  currentContactIndex.value = index
  Object.assign(contactForm, { ...row })
  contactDialogVisible.value = true
}

function handleDeleteContact(index: number) {
  ElMessageBox.confirm('确定要删除该联系人吗？', '删除确认', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  })
    .then(() => {
      contactList.value.splice(index, 1)
      ElMessage.success('删除成功')
    })
    .catch(() => {
      // 取消删除
    })
}

function handleMainContactChange() {
  // 如果设置为主联系人，将其他联系人设置为非主联系人
  if (contactForm.isMain && contactDialogType.value === 'edit' && currentContactIndex.value !== -1) {
    contactList.value.forEach((contact, index) => {
      if (index !== currentContactIndex.value) {
        contact.isMain = false
      }
    })
  }
}

function handleSaveContact() {
  // 验证必填项
  if (!contactForm.name || !contactForm.phone) {
    ElMessage.error('请填写必填项（联系人员和联系号码）')
    return
  }

  if (contactDialogType.value === 'add') {
    // 添加新联系人
    const newContact: Contact = {
      id: Date.now().toString(),
      name: contactForm.name!,
      phone: contactForm.phone!,
      address: contactForm.address || '',
      remark: contactForm.remark,
      isMain: contactForm.isMain ?? false
    }

    // 如果新联系人设为主联系人，将其他联系人设为非主联系人
    if (newContact.isMain) {
      contactList.value.forEach((contact) => {
        contact.isMain = false
      })
    }

    contactList.value.push(newContact)
    ElMessage.success('添加成功')
  } else {
    // 编辑现有联系人
    if (currentContactIndex.value !== -1) {
      const updatedContact: Contact = {
        ...contactList.value[currentContactIndex.value],
        name: contactForm.name!,
        phone: contactForm.phone!,
        address: contactForm.address || '',
        remark: contactForm.remark,
        isMain: contactForm.isMain ?? false
      }

      // 如果更新后的联系人设为主联系人，将其他联系人设为非主联系人
      if (updatedContact.isMain) {
        contactList.value.forEach((contact, index) => {
          if (index !== currentContactIndex.value) {
            contact.isMain = false
          }
        })
      }

      contactList.value[currentContactIndex.value] = updatedContact
      ElMessage.success('更新成功')
    }
  }

  contactDialogVisible.value = false
}

function handleContactDialogClose() {
  contactDialogVisible.value = false
}

function validOwner(form: Partial<Customer>) {
  if (loadingDirectory.value || !directory.value) {
    ElMessage.warning('请等待组织和用户加载完成')
    return false
  }
  if (!directory.value.matches(form.organization, form.ownerUser)) {
    ElMessage.warning('请选择所属组织和该组织的跟进人')
    return false
  }
  return true
}

async function handleSave() {
  if (saveLoading.value) return
  const name = customerForm.name?.trim()
  const number = customerForm.code?.trim()
  const creating = dialogType.value === 'add'
  if (!name || (!creating && !number) || !validOwner(customerForm)) {
    activeTab.value = 'basic'
    if (!name) ElMessage.warning('请填写客户名称')
    else if (!creating && !number) ElMessage.warning('请填写客户编号')
    return
  }
  try {
    saveLoading.value = true
    const data = { ...customerForm, name, number, contacts: contactList.value }
    if (creating) {
      const result = await CustomerAPI.addCustomer(data)
      ElMessage.success(result.message || '新增成功')
    } else {
      await CustomerAPI.updateCustomer(currentCustomerId.value, data)
      ElMessage.success('更新成功')
    }
    dialogVisible.value = false
    await loadCustomerList()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '保存客户失败')
    void loadDirectory()
  } finally {
    saveLoading.value = false
  }
}

function handleDialogClose() {
  dialogVisible.value = false
}

function handleRefresh() {
  void reloadDirectory()
  void loadCustomerList()
}

// 批量操作相关函数
function handleBatch() {
  batchActiveTab.value = selectedCustomers.value.length ? 'export' : 'import'
  batchOwner.organization = directory.value?.me?.frame || ''
  batchOwner.ownerUser = directory.value?.me?.id || ''
  batchDialogVisible.value = true
}

function handleBatchDialogClose() {
  batchDialogVisible.value = false
}

function handleUploadTemplate() {
  if (!validOwner(batchOwner)) return
  const owner = { ...batchOwner }
  const fileInput = document.createElement('input')
  fileInput.type = 'file'
  fileInput.accept = '.xlsx,.xls'
  fileInput.onchange = async (event) => {
    const files = (event.target as HTMLInputElement).files
    if (files && files.length > 0) {
      const selectedFile = files[0]
      try {
        if (selectedFile.size > 5 * 1024 * 1024) throw new Error('文件不能超过 5 MiB')
        const rows = parseCustomerWorkbook(await selectedFile.arrayBuffer())
        const result = await CustomerAPI.importCustomers(rows.map(row => ({ ...row, ...owner })))
        ElMessage.success(`成功导入 ${result.data} 条客户`)
        batchDialogVisible.value = false
        await loadCustomerList()
      } catch (error) {
        ElMessage.error(error instanceof Error ? error.message : '导入失败')
      }
    }
  }
  fileInput.click()
}
</script>

<style scoped>
.pending-owner, .el-button.pending-owner { color: #9a5600; font-weight: 500; }
.form-content > .el-alert { margin-bottom: 10px; overflow-wrap: anywhere; }
.sys-area {
  padding: 20px;
  background-color: #f0f2f5;
  min-height: 100vh;
}

/* 操作栏样式 */
.operation-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: white;
  padding: 15px 20px;
  border-radius: 8px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
  margin-bottom: 16px;
}

.operation-left {
  display: flex;
  align-items: center;
}

.operation-right {
  display: flex;
  gap: 10px;
}

.action-btn {
  min-width: 80px;
  font-size: 14px;
}

/* 三点下拉菜单样式 */
.dropdown-menu {
  position: relative;
  display: inline-block;
}

.dropdown-button {
  background: none;
  border: none;
  font-size: 20px;
  cursor: pointer;
  padding: 8px 12px;
  border-radius: 4px;
  transition: background-color 0.3s;
}

.dropdown-button:hover {
  background-color: #f5f5f5;
}

.dropdown-content {
  position: absolute;
  left: 0;
  top: 100%;
  background-color: white;
  min-width: 800px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  border-radius: 8px;
  padding: 16px;
  z-index: 1000;
  margin-top: 4px;
  max-height: calc(100vh - 100px);
  overflow-y: auto;
}

/* 搜索表单样式 */
.search-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-row {
  display: flex;
  gap: 16px;
}

.form-input,
.form-select {
  flex: 1;
}

.search-button-row {
  justify-content: flex-end;
  gap: 10px;
}

/* 确保搜索按钮没有背景色 */
.search-button-row .el-button {
  background-color: transparent !important;
  border: 1px solid #dcdfe6;
  color: #606266;
}

.search-button-row .el-button:hover {
  background-color: #ecf5ff;
  border-color: #c6e2ff;
  color: #409eff;
}

/* 分割线样式 */
.custom-divider {
  margin: 16px 0;
}

/* 主内容区域样式 */
.main-content {
  /* 移除flex布局，避免左侧空白过大 */
}

.table-section {
  padding: 0;
  background: white;
  border-radius: 8px;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

/* 表格容器样式 */
.table-container {
  padding: 0;
  max-height: calc(100vh - 240px);
  overflow-y: auto;
  font-size: 14px;
}

/* 表单样式 */
.form-content {
  padding: 20px 0;
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
  margin-bottom: 20px;
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.form-item label {
  font-size: 14px;
  color: #606266;
}

.form-item label.required::before {
  content: '*';
  color: #f56c6c;
  margin-right: 4px;
}

.automatic-code {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 12px;
  padding: 6px 11px;
  min-height: 32px;
  border-radius: 7px;
  background: #f3f6fc;
  font-size: 12px;
  color: #596b86;
}
.automatic-code strong { color: #3058a6; font-weight: 500; font-size: 14px; }

/* 联系人部分样式 */
.contact-section {
  margin-top: 10px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  padding-bottom: 8px;
  border-bottom: 1px solid #ebeef5;
}

.contact-table-container {
  overflow-x: auto;
  border: 1px solid #ebeef5;
  border-radius: 4px;
}

.no-data {
  text-align: center;
  padding: 60px 0;
  color: #909399;
  font-size: 14px;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  background-color: #fafafa;
}

/* 联系资料表单样式 */
.contact-form-content {
  padding: 10px 0;
}

.main-contact-switch {
  margin-top: 20px;
  display: flex;
  align-items: center;
}

/* 批量操作对话框样式 */
.batch-tabs .el-tabs__content {
  padding: 20px 0;
}

.import-content {
  min-height: 200px;
}

.import-instructions {
  margin: 0 0 30px 0;
  padding-left: 20px;
  color: #606266;
  font-size: 14px;
  line-height: 28px;
}

.import-instructions li {
  margin-bottom: 8px;
}

/* 响应式设计 */
@media (max-width: 768px) {
  .operation-bar {
    flex-direction: column;
    align-items: stretch;
    gap: 16px;
  }

  .operation-right {
    justify-content: center;
    flex-wrap: wrap;
  }

  .form-row {
    flex-direction: column;
  }

  .form-grid {
    grid-template-columns: 1fr;
  }

  .contact-grid {
    grid-template-columns: 1fr;
  }
}

/* 表格样式 */
:deep(.el-table) {
  border: 1px solid #ebeef5;
}

:deep(.el-table__header th) {
  text-align: center;
  background-color: #f5f7fa;
  padding: 12px 0;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

:deep(.el-table__body td) {
  text-align: center;
  padding: 12px 0;
  font-size: 14px;
  color: #606266;
  border-bottom: 1px solid #ebeef5;
}

:deep(.el-table__body tr:hover > td) {
  background-color: #f5f7fa;
}

/* 确保选择框居中 */
:deep(.el-table__row .el-checkbox__inner) {
  margin: 0 auto;
  display: block;
}

/* 操作按钮样式 */
:deep(.el-table .el-button--small) {
  padding: 6px 12px;
  font-size: 13px;
}
</style>

<style scoped>
.operation-bar{padding:4px 0 16px;box-shadow:none;gap:14px;flex-wrap:wrap;border-bottom:1px solid #e9eef5;border-radius:0}.operation-left{gap:9px;flex-wrap:wrap}.operation-right{gap:8px;flex-wrap:wrap}.dropdown-button{font-size:13px;padding:8px 12px}.dropdown-content{min-width:0;width:min(640px,calc(100vw - 80px));max-height:65vh;z-index:15;border:1px solid #e5eaf1;border-radius:10px}.sys-area{border-radius:12px;min-height:100%;background:#fff;border:1px solid #e5eaf1}.search-button-row{justify-content:flex-end}
@media(max-width:720px){.dropdown-content{position:fixed;left:16px;top:150px;width:calc(100vw - 32px);max-height:calc(100dvh - 180px)}.operation-left>.el-input{width:100%!important}.operation-left,.operation-right{width:100%}}
</style>
