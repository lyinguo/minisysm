<template>
  <section class="catalog" aria-label="业务模板">
    <div class="intro" role="status">
      <b v-if="loading">正在核对业务模板…</b>
      <b v-else-if="failed">暂时无法核对自定义模板</b>
      <b v-else-if="enabledCount">业务页可选 {{ templates.length }} 份标准模板和 {{ enabledCount }} 份自定义模板</b>
      <b v-else>业务页目前只提供 {{ templates.length }} 份标准模板</b>
      <span>启停模板只改变下载选项，不会修改已有客户、单据、库存或余额。</span>
    </div>
    <div class="catalog-search" role="search" aria-label="业务模板查询">
      <el-input v-model="keyword" clearable aria-label="搜索业务模板" :prefix-icon="Search"
        placeholder="按名称或用途搜索，如供应商、销售" />
      <el-button link type="primary" @click="keyword = ''">重置</el-button>
      <span role="status">{{ matches.length }} 类业务</span>
      <el-button class="add-template" type="primary" :icon="Plus" @click="emit('add')">新增模板</el-button>
    </div>
    <p v-if="failed" role="alert">关联模板加载失败，标准模板仍可使用。<el-button link type="primary" @click="reload">重新加载</el-button></p>
    <el-empty v-if="!matches.length" description="没有匹配的业务模板，请更换关键词或重置" />
    <div v-else class="cards">
      <article v-for="item in matches" :key="item.path" :aria-label="item.name + '导入模板'">
        <header>
          <h3><el-icon><Document /></el-icon>{{ item.name }}导入模板</h3>
          <el-button link type="primary" @click="preview = item">查看填写示例</el-button>
        </header>
        <dl class="impact">
          <dt>在哪使用</dt><dd>{{ importLocation(item) }}</dd>
          <dt>当前可选</dt>
          <dd class="live-options">
            <span>标准模板</span>
            <span v-for="row in activeFor(item)" :key="row.id" class="custom">{{ row.templateName }}</span>
            <small v-if="loading || failed">自定义模板{{ loading ? '加载中' : '待核实' }}</small>
          </dd>
          <dt>导入成功后</dt><dd>{{ item.effect }}</dd>
        </dl>
        <footer>
          <el-button type="primary" :icon="Download" @click="downloadWorkbook(item)">下载模板</el-button>
          <el-button @click="emit('add', item)">编辑模板</el-button>
          <el-button v-if="destinations.has(item.path)" @click="router.push(item.path)">去{{ item.name }}管理</el-button>
          <span v-else>当前账号没有该菜单</span>
        </footer>
        <section v-for="row in forBusiness(item)" :key="row.id" class="variant">
          <div class="title">
            <b>{{ row.templateName }}</b>
            <el-tag size="small" :type="row.status === 1 ? 'success' : 'info'">
              {{ row.status === 1 ? '已启用' : '已停用' }}
            </el-tag>
          </div>
          <p>{{ templateUsage(row).effect }}</p>
          <p v-if="row.remark">{{ row.remark }}</p>
          <div class="actions">
            <el-button link type="primary" @click="download(row)">下载</el-button>
            <el-button link type="primary" @click="emit('edit', row)">编辑</el-button>
            <el-button link @click="emit('toggle', row)">{{ row.status === 1 ? '停用' : '启用' }}</el-button>
            <el-button link type="danger" @click="emit('delete', row.id)">删除</el-button>
          </div>
        </section>
      </article>
    </div>
    <p class="footnote">需要导入采购订单或采购单时，请到对应单据的报表页下载专用模板。上面的文件只用于基础资料。</p>
    <el-dialog :model-value="!!preview" :title="preview?.name + '填写示例'" width="min(600px, 94vw)" append-to-body
      @update:model-value="preview = undefined">
      <template v-if="preview">
        <p class="preview-tip">{{ preview.instructions }}</p>
        <table>
          <thead><tr><th>Excel 列名</th><th>填写要求</th><th>示例内容</th></tr></thead>
          <tbody>
            <tr v-for="key in preview.headers" :key="key">
              <td>{{ key }}</td>
              <td><strong v-if="preview.required.includes(key)">必填</strong><span v-else>选填</span></td>
              <td>{{ preview.example[key] ?? '可留空' }}</td>
            </tr>
          </tbody>
        </table>
      </template>
      <template #footer>
        <el-button @click="preview = undefined">关闭</el-button>
        <el-button v-if="preview" type="primary" :icon="Download" @click="downloadWorkbook(preview)">下载模板</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Download, Document, Search, Plus } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { navigationEntries } from '@/utils/workspaceNavigation'
import { ElMessage } from 'element-plus'
import { downloadTemplateFile, linkedTemplates } from '@/apis/sysmanage/import'
import type { ImportTemplateList } from '@/apis/sysmanage/import/type'
import { templates, downloadWorkbook, linkedBusiness, importLocation, templateUsage, type BusinessTemplate } from './businessTemplates'

const emit = defineEmits<{
  add: [template?: BusinessTemplate]
  edit: [template: ImportTemplateList]
  toggle: [template: ImportTemplateList]
  delete: [id?: string]
}>()
const linked = ref<ImportTemplateList[]>([])
const failed = ref(false)
const loading = ref(true)
const enabledCount = computed(() => linked.value.filter(row => templateUsage(row).active).length)
let request = 0
async function reload() {
  const version = ++request
  loading.value = true
  try {
    const rows = await linkedTemplates('linked')
    if (version !== request) return
    linked.value = rows
    failed.value = false
  } catch {
    if (version !== request) return
    linked.value = []
    failed.value = true
  } finally {
    if (version === request) loading.value = false
  }
}
onMounted(reload)
defineExpose({ reload })
function forBusiness(item: BusinessTemplate) {
  return linked.value.filter(row => linkedBusiness(row.templateCode)?.type === item.type)
}
function activeFor(item: BusinessTemplate) {
  return forBusiness(item).filter(row => row.status === 1)
}
async function download(row: ImportTemplateList) {
  try {
    if (row.id) await downloadTemplateFile(row.id, row.templateName)
  } catch {
    ElMessage.error('文件不可用，请编辑并更换模板文件')
  }
}
const keyword = ref('')
const matches = computed(() => {
  const term = keyword.value.trim().toLowerCase()
  return templates.filter(item => [item.name + '导入模板', item.effect, ...forBusiness(item).map(row => row.templateName)]
    .some(value => value?.toLowerCase().includes(term)))
})
const preview = shallowRef<BusinessTemplate>()
const router = useRouter()
const user = useUserStore()
const destinations = computed(() => new Set(navigationEntries(user.menus, path => router.resolve(path).name !== 'NotFound')
  .map(entry => entry.path)))
</script>

<style scoped>
.catalog { container-type: inline-size; }
.catalog-search { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
.add-template { margin-left: auto; }
.variant { border-top: 1px solid var(--psi-border); padding-top: 12px; }
.variant .title, .actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.variant b, .variant p { overflow-wrap: anywhere; color: var(--psi-ink); }
.variant p { margin-top: 6px; color: var(--psi-muted); font-size: 13px; }
.actions { margin-top: 8px; }
.actions .el-button { margin: 0; }
.catalog-search .el-input { width: min(100%, 320px); }
.cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
article {
  border: 1px solid #dfe6f1; border-radius: 10px; padding: 18px 20px;
  display: flex; flex-direction: column; align-items: stretch; gap: 10px;
}
header, h3, footer { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
header { justify-content: space-between; }
h3 { margin: 0; font-size: 16px; color: #20334f; }
h3 .el-icon { color: var(--el-color-primary); font-size: 20px; }
p { margin: 0; color: #3f536f; line-height: 1.65; font-size: 14px; }
.intro { display: flex; flex-wrap: wrap; align-items: baseline; gap: 5px 16px; padding: 12px 14px; border-radius: 8px; margin-bottom: 16px; background: #edf8f5; color: #175e55; }
.intro b { font-weight: 600; font-size: 14px; }
.footnote, span { font-size: 13px; color: #536b78; line-height: 1.6; }
.impact { display: grid; grid-template-columns: auto 1fr; align-items: baseline; gap: 8px 16px; margin: 4px 0 auto; font-size: 13px; line-height: 1.6; }
.impact dt { color: var(--psi-muted); }
.impact dd { margin: 0; color: var(--psi-ink); overflow-wrap: anywhere; }
.live-options { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.live-options span { padding: 1px 8px; border-radius: 5px; background: var(--psi-canvas); }
.live-options .custom { color: #126454; background: #e5f7f0; }
.live-options small { color: var(--psi-muted); }
.footnote { margin-top: 14px; }
footer { margin-top: 4px; }
footer .el-button { margin: 0; }
.preview-tip { margin-bottom: 14px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; border-bottom: 1px solid #e6ebf1; padding: 8px; overflow-wrap: anywhere; }
th { background: #f5f7fc; }
strong { color: #a14e09; }
@container (max-width: 760px) {
  .cards { grid-template-columns: minmax(0, 1fr); gap: 10px; }
  .impact { grid-template-columns: auto minmax(0, 1fr); gap: 7px 10px; }
  article { padding: 14px; }
  footer .el-button { padding-inline: 8px; }
  footer { gap: 6px; }
}
</style>
