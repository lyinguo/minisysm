<template>
  <div class="settings-page" v-loading="loading">
    <div v-if="!ready && !failure" role="status" aria-live="polite">
      <h2>系统设置</h2><p>正在读取当前设置…</p>
      <el-skeleton :rows="4" animated />
    </div>
    <el-alert v-if="failure" type="error" :closable="false" :title="failure" show-icon>
      <el-button @click="load">重新读取</el-button>
    </el-alert>
    <div v-else-if="ready" class="settings-layout">
      <nav aria-label="选择设置">
        <button v-for="item in sections" :key="item.key" type="button"
          :aria-current="active === item.key ? 'page' : undefined" :disabled="busy" @click="select(item.key)">
          <span>{{ item.label }}<small>{{ item.place }}</small></span>
          <span class="count">{{ count(item.key) }}</span>
        </button>
        <el-button text :disabled="dirty || busy" @click="load">重新读取</el-button>
      </nav>
      <section class="editor">
        <div class="heading">
          <div><h2>{{ section.label }}</h2><p>{{ section.help }}</p></div>
          <el-button v-if="canVisit" plain :disabled="busy || dirty" @click="router.push(section.path)">
            去{{ section.target }} ↗
          </el-button>
        </div>
        <div class="usage">
          <strong>{{ section.place }}</strong>
          <span>{{ section.step }}</span>
        </div>
        <el-alert v-if="issue" :title="issue" type="warning" show-icon :closable="false" />
        <fieldset v-else :disabled="busy">
          <template v-if="isList(active)">
            <div class="entry">
              <el-input v-model="input" :maxlength="32" clearable :disabled="busy"
                :placeholder="'输入' + section.label + '，例如' + section.example" @keyup.enter="applyInput" />
              <el-button type="primary" plain :disabled="!input.trim() || busy" @click="applyInput">
                {{ editIndex < 0 ? '添加选项' : '确认改名' }}
              </el-button>
              <el-button v-if="editIndex >= 0" text @click="cancelInput">取消</el-button>
            </div>
            <div v-if="!list.length" class="empty">
              尚未配置。{{ defaults[active].length ? '当前默认提供「' + defaults[active].join('、') + '」。' : '新增商品时也能手动输入品牌。' }}
            </div>
            <div v-for="(item, index) in list" :key="item" class="choice">
              <b>{{ item }}</b>
              <span v-if="index === 0 && autoDefault" class="tag">新增时默认</span>
              <div class="actions">
                <el-button v-if="index && autoDefault" link @click="first(index)">设为默认</el-button>
                <el-button link type="primary" @click="edit(index)">改名</el-button>
                <el-button link type="danger" @click="remove(index)">移除</el-button>
              </div>
            </div>
            <div class="preview">
              <span>保存后的下拉选项</span>
              <el-select v-model="preview" clearable :disabled="!available.length" :placeholder="available.length ? '点开试选' : '可手动输入品牌'">
                <el-option v-for="value in available" :key="value" :label="value" :value="value" />
              </el-select>
            </div>
            <p>改名或移除只影响今后可选的内容，原有资料和历史单据保留原值。</p>
          </template>
          <template v-else-if="active === 'basic'">
            <label v-for="item in basic" :key="item.key" class="basic-field">
              <strong>{{ item.label }}</strong>
              <el-input v-model="draft[item.key]" :type="item.key === 'notice' ? 'textarea' : 'text'"
                :disabled="busy || !!original.errors[item.key]" :maxlength="item.key === 'notice' ? 300 : 64" :rows="3" />
              <small>{{ original.errors[item.key] || item.help }}</small>
            </label>
          </template>
          <template v-else-if="active === 'logistics'">
            <div class="entry">
              <el-input v-model="carrier" placeholder="物流公司名称" maxlength="32" :disabled="busy" />
              <el-input v-model="carrierKey" placeholder="查询代码，如 shunfeng" maxlength="32" :disabled="busy" />
              <el-button type="primary" plain :disabled="busy" @click="addCarrier">添加物流</el-button>
            </div>
            <p>查询代码由物流查询平台提供，不确定时请保留“自动识别”。暂停使用可关闭开关。</p>
            <div v-for="(item, index) in draft.logistics" :key="item.key" class="choice">
              <b>{{ item.name }}</b><small>{{ item.key }}</small>
              <div class="actions">
                <el-switch v-model="item.enable" :disabled="busy || item.key === 'auto'" :aria-label="item.name" />
                <el-button v-if="item.key !== 'auto'" link type="danger" @click="draft.logistics.splice(index, 1)">移除</el-button>
              </div>
            </div>
          </template>
          <template v-else>
            <h3>功能参数暂只读</h3>
            <p>下方显示的是已存配置。单据审核、库存检查和金额计算以实际业务流程为准。</p>
            <div v-for="rule in rules" :key="String(rule[0])" class="choice">
              <span>{{ rule[0] }}</span>
              <el-switch v-if="typeof rule[1] === 'boolean'" :model-value="rule[1]" disabled :aria-label="String(rule[0])" />
              <b v-else>{{ rule[1] ?? '未设置' }}</b>
            </div>
          </template>
        </fieldset>
        <footer v-if="active !== 'fun' && !issue">
          <span role="status">{{ status || (dirty ? '有修改尚未保存' : '当前没有未保存的修改') }}</span>
          <el-button :disabled="!dirty || busy" @click="reset">撤销修改</el-button>
          <el-button type="primary" :disabled="!dirty || busy" :loading="saving" @click="save">保存{{ section.label }}</el-button>
        </footer>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useUserStore } from '@/stores/user'
import { navigationEntries } from '@/utils/workspaceNavigation'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { saveSystemSettings } from '@/apis/advancedSettings/systemSettings'
import { basicKeys, defaults, readSettings, refreshSettings, type ListKey, type SettingKey } from '@/composables/useBusinessSettings'

type Tab = ListKey | 'basic' | 'fun' | 'logistics'
const sections: { key: Tab; label: string; place: string; step: string; help: string; target: string; path: string; example?: string }[] = [
  { key: 'crCategory', label: '客户类别', place: '客户管理', step: '新增客户 → 客户类别，也可按类别筛选客户', help: '区分客户从哪里来，例如零售客户、经销商。', example: '经销商', target: '客户管理', path: '/customer-manage' },
  { key: 'crGrade', label: '客户等级', place: '客户管理', step: '新增客户 → 客户等级，也可按等级筛选客户', help: '标记需要重点跟进的客户。等级不会自动改变销售价格。', example: '重点客户', target: '客户管理', path: '/customer-manage' },
  { key: 'srCategory', label: '供应商类别', place: '供应商管理', step: '新增供应商 → 供应商类别，也可按类别筛选供应商', help: '按供货类型找供应商。采购时哪些商品能选这家，仍需在「供应商品」里维护。', example: '包装材料商', target: '供应商管理', path: '/supplier-manage' },
  { key: 'brand', label: '商品品牌', place: '商品管理', step: '新增商品 → 商品品牌，也可按品牌筛选商品', help: '统一品牌写法，方便采购和销售查找同品牌的不同商品。', example: '晨光', target: '商品管理', path: '/product-manage' },
  { key: 'unit', label: '计量单位', place: '商品管理', step: '新增商品 → 商品单位', help: '设置商品按什么单位计数。新增“箱”不会自动换算成多少件。', example: '箱', target: '商品管理', path: '/product-manage' },
  { key: 'logistics', label: '物流公司', place: '采购与销售单据', step: '打开带物流信息的单据 → 点击物流单号左侧的公司名', help: '选择录单时能用的承运商。这里不会通知快递公司发货。', target: '销售单', path: '/sales-order' },
  { key: 'basic', label: '名称与公告', place: '侧栏与工作台', step: '系统名称显示在左上角，公司和公告显示在工作台', help: '让同事知道正在使用哪家公司的系统，或发布盘点等内部通知。', target: '工作台', path: '/dashboard' },
  { key: 'fun', label: '功能参数', place: '只读参考', step: '采购订单仍需按单据页面提示提交和审核', help: '这些参数尚未统一接入各业务模块，不能在这里切换业务规则。', target: '', path: '' }
]
const basic = [
  { key: 'name', label: '系统名称', help: '显示在侧栏顶部，建议使用简称。' },
  { key: 'company', label: '公司名称', help: '显示在工作台，不修改客户或供应商抬头。' },
  { key: 'notice', label: '工作台公告', help: '所有可读取设置的用户都能看到，留空即可撤下。' },
  { key: 'icp', label: '备案信息', help: '仅在这里留档，不会自动办理备案。' }
] as const

const user = useUserStore()
const router = useRouter()
const active = ref<Tab>('crCategory')
const section = computed(() => sections.find(s => s.key === active.value)!)
const canVisit = computed(() => section.value.path === '/dashboard' || section.value.path && navigationEntries(user.menus,
  path => router.resolve(path).name !== 'NotFound').some(item => item.path === section.value.path))
const ready = ref(false)
const failure = ref('')
const loading = ref(false)
const saving = ref(false)
const busy = computed(() => loading.value || saving.value)
const original = ref(readSettings([]))
const draft = ref(readSettings([]).fields)
const input = ref('')
const preview = ref('')
const carrier = ref('')
const carrierKey = ref('')
const editIndex = ref(-1)
const status = ref('')
const isList = (key: Tab): key is ListKey => Object.prototype.hasOwnProperty.call(defaults, key)
const list = computed(() => isList(active.value) ? draft.value[active.value] : [])
const available = computed(() => list.value.length ? list.value : isList(active.value) ? defaults[active.value] : [])
const autoDefault = computed(() => ['crCategory', 'crGrade', 'srCategory'].includes(active.value))
const issue = computed(() => active.value === 'basic' ? '' : original.value.errors[active.value])
const changed = computed(() => {
  const keys: readonly SettingKey[] = active.value === 'basic' ? basicKeys : active.value === 'fun' ? [] : [active.value]
  return keys.filter(key => JSON.stringify(draft.value[key]) !== JSON.stringify(original.value.fields[key]))
})
const dirty = computed(() => !!(changed.value.length || input.value.trim() || carrier.value.trim() || carrierKey.value.trim()))
const rules = computed(() => {
  const f = draft.value.fun
  const digits = f.digit as { nums?: number; money?: number } | undefined
  const translate = (value: unknown, labels: Record<string,string>) => labels[String(value)] ?? value
  return [
    ['自动审核', f.examine], ['启用税金', f.tax], ['税率', f.rate == null ? undefined : f.rate + '%'],
    ['允许负库存', f.contain], ['计价方法', translate(f.valuation, { base: '基础计价', ma: '移动平均', fifo: '先进先出' })],
    ['核算类型', translate(f.branch, { 0: '分仓核算', 1: '总仓核算' })],
    ['成本规则', translate(f.rule, { def: '结存结余', aux: '辅助属性', batch: '批次日期', attr_batch: '属性批次' })],
    ['数量小数位', digits?.nums], ['金额小数位', digits?.money], ['报表天数', f.days]
  ]
})
function count(key: Tab) {
  if (key !== 'basic' && original.value.errors[key]) return '待检查'
  if (isList(key)) return draft.value[key].length || '未配置'
  if (key === 'logistics') return draft.value.logistics.filter(c => c.enable).length
  return key === 'fun' ? '只读' : ''
}
watch([draft, input, carrier, carrierKey], () => { status.value = '' }, { deep: true, flush: 'sync' })
function cancelInput() { input.value = ''; editIndex.value = -1 }
function reset() {
  draft.value = JSON.parse(JSON.stringify(original.value.fields))
  cancelInput()
  carrier.value = carrierKey.value = preview.value = status.value = ''
}
function select(key: Tab) {
  if (key === active.value) return
  if (dirty.value) return ElMessage.warning('请先保存或撤销本页修改')
  active.value = key
  reset()
}
function edit(index: number) {
  editIndex.value = index
  input.value = list.value[index]
}
function remove(index: number) {
  list.value.splice(index, 1)
  cancelInput()
  preview.value = ''
}
function first(index: number) {
  list.value.unshift(...list.value.splice(index, 1))
  cancelInput()
}
function applyInput() {
  const text = input.value.trim()
  if (!text) return false
  if (list.value.some((v, i) => i !== editIndex.value && v.toLowerCase() === text.toLowerCase())) {
    ElMessage.warning('该选项已存在')
    return false
  }
  if (editIndex.value < 0) list.value.push(text)
  else list.value[editIndex.value] = text
  cancelInput()
  preview.value = text
  return true
}
function addCarrier() {
  const key = carrierKey.value.trim().toLowerCase()
  const name = carrier.value.trim()
  if (!name || !/^[a-z0-9_-]{1,32}$/.test(key) || draft.value.logistics.some(c => c.name === name || c.key.toLowerCase() === key)) {
    ElMessage.warning('请填写不同的公司名和查询代码，代码仅支持字母、数字、短横线和下划线')
    return false
  }
  draft.value.logistics.push({ key, name, enable: true })
  carrier.value = carrierKey.value = ''
  return true
}
async function load() {
  if (busy.value || dirty.value) return
  failure.value = ''
  loading.value = true
  try {
    original.value = await refreshSettings(true)
    reset()
    ready.value = true
  } catch {
    failure.value = '未能读取系统设置，请点击重新读取。未加载的设置不能保存。'
  } finally { loading.value = false }
}
onMounted(load)
usePageRevisit(load)

async function save() {
  if (busy.value || !ready.value || issue.value || active.value === 'fun') return
  if (isList(active.value) && input.value.trim() && !applyInput()) return
  if (active.value === 'logistics' && (carrier.value.trim() || carrierKey.value.trim()) && !addCarrier()) return
  if (!changed.value.length) return
  if (active.value === 'basic') {
    for (const key of basicKeys) {
      draft.value[key] = draft.value[key].trim()
      if ((key === 'name' || key === 'company') && changed.value.includes(key) && !draft.value[key]) {
        return ElMessage.warning('系统名称和公司名称不能为空')
      }
    }
  }
  if (active.value === 'logistics' && !draft.value.logistics.some(c => c.enable)) return ElMessage.warning('请至少启用一家物流公司')
  const changes = changed.value.map(key => ({ ...original.value.source[key], name: key, info: JSON.stringify(draft.value[key]) }))
  if (!changes.length) return
  if (changes.some(row => !row.id || new TextEncoder().encode(row.info).length > 1024)) {
    return ElMessage.error('配置缺失或内容超过 1024 字节，请检查或精简后再保存')
  }
  saving.value = true
  try {
    await ElMessageBox.confirm('保存后，团队在' + section.value.place + '会看到新内容。历史资料不会改写。', '保存' + section.value.label + '？',
      { confirmButtonText: '确认保存', cancelButtonText: '继续编辑' })
    const latest = await refreshSettings(true)
    if (changes.some(row => latest.source[row.name]?.id !== row.id || latest.source[row.name]?.info !== original.value.source[row.name]?.info)) {
      status.value = '设置已被别人修改，请撤销本次修改并重新读取。'
      return
    }
    const result = await saveSystemSettings(changes)
    if (result.code !== 10000) throw Error()
    const verified = await refreshSettings(true)
    if (changes.some(row => JSON.stringify(verified.fields[row.name]) !== row.info || !verified.source[row.name])) throw Error()
    original.value = verified
    reset()
    status.value = '已保存，可前往' + section.value.place + '查看'
    ElMessage.success('已保存' + section.value.label)
  } catch (e) {
    if (e !== 'cancel' && e !== 'close') status.value = '未能确认保存结果。请保留输入，检查连接后重试。'
  } finally { saving.value = false }
}
</script>

<style scoped>
.settings-page {
  --line: var(--psi-border, #dce5e8);
  --ink: var(--psi-ink, #19334a);
  --accent: var(--psi-accent, #08786e);
  color: var(--ink);
  padding: 6px 0 18px;
  max-width: 1240px;
  margin: 0 auto;
  font-size: 14px;
  line-height: 1.6;
}
.settings-page :is(h2, h3, p) { margin: 0; }
.settings-page h2 { font-size: 20px; }
.settings-page p, small { color: var(--psi-muted, #516879); margin-top: 4px; }
small { display: block; font-size: 12px; font-weight: 400; }
.heading, .entry, .choice, .preview, footer, nav button:not(.el-button), .actions { display: flex; align-items: center; gap: 10px; }
.heading, nav button:not(.el-button) { justify-content: space-between; }
.heading { flex-wrap: wrap; margin-bottom: 20px; }
.settings-layout { display: grid; grid-template-columns: 218px minmax(0, 1fr); gap: 18px; align-items: start; }
nav, .editor { background: white; border-radius: 14px; border: 1px solid var(--line); box-shadow: 0 4px 14px #19334a05; }
nav { padding: 8px; display: grid; gap: 3px; }
nav button:not(.el-button) { text-align: left; font: inherit; border: 0; background: none; padding: 10px 12px; border-radius: 9px; color: inherit; cursor: pointer; }
nav button:not(.el-button):hover { background: #f3f7f8; }
nav button:not(.el-button)[aria-current] { background: #e7f5f2; color: var(--accent); font-weight: 650; }
.settings-layout nav :deep(.el-button) { margin: 0; color: #506577; }
.count { font-size: 12px; font-variant-numeric: tabular-nums; }
.editor { min-width: 0; padding: clamp(16px, 2vw, 28px); }
.usage { display: flex; align-items: baseline; gap: 4px 16px; flex-wrap: wrap; background: #f0f7f7; color: #305456; padding: 13px 16px; border-radius: 9px; margin-bottom: 22px; }
.usage strong { color: var(--accent); }
fieldset { min-width: 0; padding: 0; border: 0; margin: 0; }
.entry { margin-bottom: 14px; }
.entry :deep(.el-input) { flex: 1; }
.settings-page :deep(.el-button + .el-button) { margin-left: 0; }
.empty { padding: 20px 12px; text-align: center; border: 1px dashed var(--line); border-radius: 8px; }
.choice { justify-content: space-between; padding: 12px 6px; border-bottom: 1px solid var(--line); flex-wrap: wrap; overflow-wrap: anywhere; }
.actions { margin-left: auto; }
.tag { background: #ecf7f4; color: #176d60; font-size: 12px; padding: 2px 7px; border-radius: 6px; }
.preview { margin: 24px 0 10px; flex-wrap: wrap; }
.preview :deep(.el-select) { max-width: 230px; }
.basic-field { display: grid; gap: 4px; margin-bottom: 14px; }
footer { border-top: 1px solid var(--line); padding-top: 18px; margin-top: 24px; flex-wrap: wrap; }
footer span { margin-right: auto; font-size: 13px; color: #456474; }
@media (max-width: 860px) {
  .settings-layout { grid-template-columns: minmax(0, 1fr); }
  nav { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  nav button:not(.el-button) { padding: 8px; }
  nav small { display: none; }
  .entry { flex-wrap: wrap; }
  .entry :deep(.el-input) { min-width: 150px; }
  footer span { width: 100%; }
}
</style>
