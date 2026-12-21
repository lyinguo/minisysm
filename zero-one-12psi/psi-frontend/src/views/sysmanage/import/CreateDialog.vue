<template>
  <el-dialog
    :model-value="visible"
    :title="mode === 'edit' ? '编辑模板' : source ? '编辑' + source.name + '模板' : '新增模板'"
    width="min(610px, 94vw)" top="6vh" :close-on-click-modal="false"
    :close-on-press-escape="!saving" :show-close="!saving" @close="emit('cancel')"
  >
    <el-form label-position="top" class="template-form" @submit.prevent>
      <p v-if="source" class="hint">保存为新的业务模板，标准模板会保留。启用后可在{{ source.name }}管理中选择。</p>
      <el-form-item label="关联业务" required>
        <el-select v-model="business" aria-label="关联业务" placeholder="请选择业务" @change="businessChanged">
          <el-option v-for="item in templates" :key="item.type" :label="item.name + '管理'" :value="item.type" />
          <el-option label="仅存档，暂不关联" value="archive" />
        </el-select>
        <div v-if="target" class="tip">
          <div>保存后　{{ importLocation(target) }} {{ enabled ? '可选用此模板' : '不显示此模板' }}</div>
          <div>导入后　{{ target.effect }}</div>
        </div>
        <div v-else-if="business === 'archive'" class="tip">仅保存在模板管理，不会出现在任何业务页。</div>
      </el-form-item>
      <el-form-item label="模板名称" required>
        <el-input v-model="name" placeholder="例如：门店客户导入模板" maxlength="80" clearable />
      </el-form-item>
      <el-form-item v-if="business" label="模板文件" required>
        <el-radio-group v-model="action" aria-label="模板文件">
          <el-radio-button v-if="mode === 'edit'" value="keep">保留原文件</el-radio-button>
          <el-radio-button v-if="target" value="generate">在线制作</el-radio-button>
          <el-radio-button value="upload">{{ mode === 'edit' ? '更换文件' : '上传文件' }}</el-radio-button>
        </el-radio-group>
        <div v-if="action === 'keep'" class="file-box">
          <TemplateDownload v-if="visible" compact :id="formData?.id" :name="name" @examples="emit('examples')" />
        </div>
        <div v-else-if="target && action === 'generate'" class="file-box">
          <p class="tip">首张表自动生成，列名与顺序按业务固定。可修改第二张表的填写示例，请勿填写真实资料。</p>
          <p v-if="mode === 'edit'" class="tip">{{ hint }} 保存后将重新生成 Excel，取代原文件。</p>
          <el-collapse v-if="!reading">
            <el-collapse-item :title="'编辑填写示例 · ' + target.headers.length + ' 列'" name="examples">
              <div class="examples">
                <label v-for="key in target.headers" :key="key">
                  {{ key }} <span v-if="target.required.includes(key)">必填</span>
                  <el-input v-model="example[key]" :aria-label="key + '示例'" maxlength="100" placeholder="可留空" />
                </label>
              </div>
            </el-collapse-item>
          </el-collapse>
        </div>
        <div v-else class="file-box">
          <input ref="picker" type="file" accept=".xlsx,.xls" aria-label="选择模板文件" @change="pickFile" />
          <div class="tip">限 5 MiB。{{ target ? '首表只留表头，示例放在第二张表，不能上传已填写的客户等业务资料。' : '仅保存文件，不会出现在业务页面。' }}</div>
          <el-button v-if="target" link type="primary" @click="downloadWorkbook(target)">下载{{ target.name }}标准模板</el-button>
        </div>
      </el-form-item>
      <el-form-item label="使用说明">
        <el-input v-model="remark" type="textarea" :rows="2" maxlength="240" show-word-limit
          placeholder="说明适用场景和填写要求，业务人员选择模板时可见" />
      </el-form-item>
      <el-form-item v-if="target" class="status">
        <el-switch v-model="enabled" aria-label="启用模板" />
        <span>{{ enabled ? '启用，业务页面可选择下载' : '停用，仅在模板管理中可见' }}</span>
      </el-form-item>
      <p v-if="error" role="alert" class="invalid">{{ error }}</p>
    </el-form>
    <template #footer>
      <el-button :disabled="saving" @click="emit('cancel')">取消</el-button>
      <el-button type="primary" :loading="saving" :disabled="reading" @click="save">{{ mode === 'edit' ? '保存' : '添加' }}</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { read, utils, write } from 'xlsx'
import { templateContents } from '@/apis/sysmanage/import'
import type { ImportTemplateForm, ImportTemplateList } from '@/apis/sysmanage/import/type'
import { downloadWorkbook, importWorkbook, importLocation, linkedBusiness, templates, type BusinessTemplate } from './businessTemplates'
import TemplateDownload from './TemplateDownload.vue'

const props = defineProps<{
  visible: boolean
  formData?: ImportTemplateList
  mode: 'add' | 'edit'
  source?: BusinessTemplate
  archive: boolean
  saving: boolean
  failure: string
}>()
const emit = defineEmits<{
  save: [data: ImportTemplateForm]
  cancel: []
  examples: []
}>()
const name = ref('')
const remark = ref('')
const business = ref('')
const enabled = ref(true)
const action = ref<'upload' | 'keep' | 'generate'>('upload')
const picker = ref<HTMLInputElement>()
const example = ref<Record<string, string | number>>({})
const problem = ref('')
const hint = ref('')
const reading = ref(false)
const error = computed(() => problem.value || props.failure)
const target = computed(() => templates.find(item => item.type === business.value))

function businessChanged() {
  example.value = { ...target.value?.example }
  problem.value = ''
  if (!target.value && action.value === 'generate') action.value = 'upload'
  if (props.mode === 'add' && target.value && !picker.value?.files?.length) action.value = 'generate'
}
watch(() => props.visible, open => {
  if (!open) return
  const saved = props.formData
  name.value = saved?.templateName ?? (props.source ? props.source.name + '导入模板（自定义）' : '')
  remark.value = saved?.remark ?? ''
  business.value = props.source?.type ?? linkedBusiness(saved?.templateCode)?.type ?? (saved || props.archive ? 'archive' : '')
  enabled.value = saved ? saved.status === 1 : true
  action.value = saved ? 'keep' : props.source ? 'generate' : 'upload'
  example.value = { ...target.value?.example }
  problem.value = ''
  if (picker.value) picker.value.value = ''
})

watch([action, business, () => props.visible], async (_, __, onCleanup) => {
  reading.value = false
  const item = target.value
  const original = props.formData
  if (!props.visible || action.value !== 'generate' || !item || !original?.id) return
  hint.value = '使用当前业务的标准示例。'
  if (item.type !== linkedBusiness(original.templateCode)?.type) return
  let cancelled = false
  onCleanup(() => { cancelled = true })
  reading.value = true
  hint.value = '正在读取原填写示例…'
  try {
    const bytes = await templateContents(original.id)
    if (cancelled) return
    const sheet = read(bytes, { type: 'array', sheetRows: 2 }).Sheets['填写示例']
    if (!sheet) throw new Error()
    const [headers, values] = utils.sheet_to_json<(string | number)[]>(sheet, { header: 1, defval: '' })
    if (!values || !item.headers.every((key, index) => headers[index] === key)) throw new Error()
    example.value = Object.fromEntries(item.headers.map((key, i) => [key, values[i] ?? '']))
    hint.value = '已载入原填写示例。'
  } catch {
    if (!cancelled) hint.value = '无法识别原示例，已使用标准示例。'
  } finally {
    if (!cancelled) reading.value = false
  }
})

function pickFile() {
  const file = picker.value?.files?.[0]
  if (file && !name.value.trim()) name.value = file.name.replace(/\.xlsx?$/i, '')
  problem.value = ''
}

function save() {
  if (props.saving || reading.value) return
  problem.value = ''
  if (!business.value) {
    problem.value = '请选择关联业务，或选择仅存档'
    return
  }
  if (!name.value.trim()) {
    problem.value = '请输入模板名称'
    return
  }
  let file: File | undefined
  if (action.value === 'generate' && target.value) {
    const item = target.value
    const missing = item.required.find(key => !String(example.value[key] ?? '').trim())
    if (missing) {
      problem.value = '请展开填写示例，补充“' + missing + '”'
      return
    }
    const book = importWorkbook({ ...item, example: example.value, instructions: remark.value.trim() || item.instructions })
    file = new File([write(book, { type: 'array', bookType: 'xlsx' })], 'template.xlsx')
  } else if (action.value === 'upload') {
    file = picker.value?.files?.[0]
    if (!file || !/\.xlsx?$/i.test(file.name) || !file.size || file.size > 5 * 1024 * 1024) {
      problem.value = '请选择不超过 5 MiB 的非空 Excel 文件'
      return
    }
  }
  emit('save', {
    id: props.formData?.id, templateName: name.value.trim(), remark: remark.value.trim(),
    businessType: business.value, status: target.value && enabled.value ? 1 : 0, file
  })
}
</script>

<style scoped>
.template-form { max-height: 64dvh; overflow-y: auto; padding: 0 6px 0 1px; }
.template-form :deep(.el-form-item) { margin-bottom: 14px; }
.file-box { width: 100%; margin-top: 10px; }
.file-box input { width: 100%; }
.tip, .hint { color: var(--psi-muted); line-height: 1.65; font-size: 13px; margin: 5px 0 0; }
.hint { padding: 10px 12px; background: #eff9f6; color: #14685e; margin: 0 0 12px; border-radius: 8px; }
.examples { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px 14px; }
.examples span { color: #92551f; font-size: 12px; }
.status span { margin-left: 8px; font-size: 13px; }
.invalid { color: #ad3b30; margin: 4px 0; }
</style>
