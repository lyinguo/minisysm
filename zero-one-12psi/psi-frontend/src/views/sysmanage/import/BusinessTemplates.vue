<template>
  <section class="catalog" aria-label="业务模板">
    <p class="intro">可从标准模板编辑一份新模板，也可上传自己的 Excel。启用后，在对应业务的“导入数据”窗口选择下载。</p>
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
        <p>{{ item.effect }}</p>
        <div class="destination">导入位置　{{ item.name }}管理 → {{ item.entry }} → 导入数据</div>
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
import { templates, downloadWorkbook, linkedBusiness, type BusinessTemplate } from './businessTemplates'

const emit = defineEmits<{
  add: [template?: BusinessTemplate]
  edit: [template: ImportTemplateList]
  toggle: [template: ImportTemplateList]
  delete: [id?: string]
}>()
const linked = ref<ImportTemplateList[]>([])
const failed = ref(false)
let request = 0
async function reload() {
  const version = ++request
  try {
    const rows = await linkedTemplates('linked')
    if (version !== request) return
    linked.value = rows
    failed.value = false
  } catch {
    if (version !== request) return
    linked.value = []
    failed.value = true
  }
}
onMounted(reload)
defineExpose({ reload })
function forBusiness(item: BusinessTemplate) {
  return linked.value.filter(row => linkedBusiness(row.templateCode)?.type === item.type)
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
.intro { padding: 10px 14px; border-radius: 7px; margin-bottom: 16px; background: #edf8f5; color: #225f56; }
.destination, .footnote, span { font-size: 13px; color: #61738d; line-height: 1.6; }
.destination { margin-top: auto; }
.footnote { margin-top: 14px; }
footer { margin-top: 4px; }
footer .el-button { margin: 0; }
.preview-tip { margin-bottom: 14px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; border-bottom: 1px solid #e6ebf1; padding: 8px; overflow-wrap: anywhere; }
th { background: #f5f7fc; }
strong { color: #a14e09; }
@container (max-width: 760px) {
  .cards { grid-template-columns: 1fr; gap: 10px; }
  article { padding: 14px; }
  footer .el-button { padding-inline: 8px; }
  footer { gap: 6px; }
}
</style>
