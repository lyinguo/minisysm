<template>
  <section class="organization-manage" v-loading="loading">
    <header>
      <div>
        <h2>组织结构 <span>{{ rows.length }} 个组织</span></h2>
        <p>全公司组织名称不能重复。改名后，人员、客户、供应商和历史单据仍按原标识关联。</p>
      </div>
      <div class="actions">
        <el-button @click="load" :disabled="saving">刷新</el-button>
        <el-button type="primary" @click="open()" :disabled="!!loadError || saving">新增组织</el-button>
      </div>
    </header>
    <el-alert v-if="loadError" :title="loadError" type="error" :closable="false" />
    <div class="filters">
      <el-input v-model="keyword" clearable placeholder="搜索组织名称、上级或标识" aria-label="搜索组织名称、上级或标识" />
      <el-button v-if="duplicateCount" :type="duplicatesOnly ? 'primary' : 'warning'" plain
        @click="duplicatesOnly = !duplicatesOnly">
        {{ duplicatesOnly ? '查看全部' : '只看重名组织（' + duplicateCount + '）' }}
      </el-button>
      <span v-if="filtered">找到 {{ visible.length }} 个组织</span>
    </div>
    <div class="directory">
      <div class="head columns">
        <strong>组织名称</strong><strong>上级组织</strong><strong>组织标识</strong><strong>操作</strong>
      </div>
      <div v-for="row in visible" :key="row.id" class="org-row columns">
        <div class="name" :style="{ '--depth': filtered ? 0 : Math.min(row.depth, 6) }">
          <button v-if="!filtered && row.children?.length" class="toggle" type="button"
            :aria-label="(collapsed.has(row.id) ? '展开' : '收起') + row.label"
            :aria-expanded="!collapsed.has(row.id)" @click="toggle(row.id)">
            {{ collapsed.has(row.id) ? '▸' : '▾' }}
          </button>
          <i v-else />
          <b :title="row.path">{{ row.name }}</b>
          <el-tag v-if="row.duplicate" type="warning" size="small">重名</el-tag>
          <el-tag v-else-if="!row.parentName" size="small">顶级</el-tag>
        </div>
        <div class="parent" :title="row.path">{{ row.parentName || '无上级' }}</div>
        <code>{{ row.id }}</code>
        <div class="actions">
          <el-button v-if="row.id !== '0'" link type="primary" @click="open(undefined, row.id)">加下级</el-button>
          <el-button link type="primary" @click="open(row)">编辑</el-button>
          <el-button link type="danger" :disabled="!!deleteReason(row) || saving"
            :title="deleteReason(row)" @click="remove(row)">删除</el-button>
        </div>
      </div>
      <el-empty v-if="!visible.length && !loading && !loadError" :description="filtered ? '没有符合条件的组织' : '请先新增顶级组织'" />
    </div>

    <el-dialog v-model="show" :title="current ? '编辑组织' : '新增组织'" width="min(500px, 94vw)"
      :close-on-click-modal="false" :close-on-press-escape="!saving" :show-close="!saving" destroy-on-close>
      <el-form ref="form" :model="draft" :rules="rules" label-position="top" @submit.prevent="save">
        <el-form-item v-if="current" label="组织标识">
          <code>{{ current.id }}</code>
        </el-form-item>
        <el-form-item label="组织名称" prop="name" required>
          <el-input v-model="draft.name" maxlength="32" show-word-limit placeholder="例如 华东采购部" />
        </el-form-item>
        <el-form-item label="上级组织" prop="pid" :required="!isRoot">
          <span v-if="isRoot">顶级组织，无上级</span>
          <el-select v-else v-model="draft.pid" filterable placeholder="按名称或标识选择上级组织" style="width:100%">
            <el-option v-for="item in parents" :key="item.id" :value="item.id"
              :label="item.path + ' · ' + item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="同级排序（数字小的排在前面）" prop="sort">
          <el-input-number v-model="draft.sort" :min="0" :max="9999" :precision="0" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="draft.remark" type="textarea" maxlength="256" placeholder="可选，填写部门职责" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="saving" @click="show = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, reactive, shallowRef, onMounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { getOrganizationList, addOrganization, updateOrganization, deleteOrganization } from '@/apis/advancedSettings/organization'
import type { OrganizationListDTO } from '@/apis/advancedSettings/organization/type'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
import { organizationRows, checkOrganizationName, validParents, organizationChanged, type OrganizationRow } from '@/utils/organizationNames'

const tree = shallowRef<OrganizationListDTO[]>([])
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
const keyword = ref('')
const duplicatesOnly = ref(false)
const collapsed = reactive(new Set<string>())
const show = ref(false)
const current = shallowRef<OrganizationRow>()
const form = ref<FormInstance>()
const draft = reactive({ name: '', pid: '', remark: '', sort: 0 })
const rows = computed(() => organizationRows(tree.value))
const roots = computed(() => rows.value.filter(row => !row.parentName))
const duplicateCount = computed(() => rows.value.filter(row => row.duplicate).length)
const filtered = computed(() => !!keyword.value.trim() || duplicatesOnly.value)
const visible = computed(() => {
  const search = keyword.value.trim().toLowerCase()
  return rows.value.filter(row => {
    if (!filtered.value) return !row.ancestors.some(id => collapsed.has(id))
    if (duplicatesOnly.value && !row.duplicate) return false
    return [row.name, row.parentName, row.id].some(v => v.toLowerCase().includes(search))
  })
})
const parents = computed(() => validParents(rows.value, current.value?.id ?? ''))
const isRoot = computed(() => current.value ? !current.value.parentName : !rows.value.length)
const rules: FormRules = {
  name: [{ trigger: ['blur', 'change'], validator: (_rule, value, done) => {
    const error = checkOrganizationName(value || '', rows.value, current.value?.id ?? '')
    done(error ? new Error(error) : undefined)
  } }],
  pid: [{ trigger: 'change', validator: (_rule, value, done) => {
    if (!isRoot.value && !parents.value.some(item => item.id === value)) done(new Error('请选择有效的上级组织'))
    else done()
  } }],
  sort: [{ required: true, type: 'number', message: '请填写排序数字' }]
}

function toggle(id: string) {
  if (collapsed.has(id)) collapsed.delete(id)
  else collapsed.add(id)
}

async function load() {
  if (loading.value) return
  loading.value = true
  try {
    const result = await getOrganizationList()
    if (result.code !== 10000 || !Array.isArray(result.data)) throw new Error(result.message || '未取得组织结构')
    organizationRows(result.data)
    tree.value = result.data
    loadError.value = ''
    if (!duplicateCount.value) duplicatesOnly.value = false
  } catch (error) {
    loadError.value = '组织加载失败，请刷新。' + extractErrorMessage(error)
    tree.value = []
  } finally {
    loading.value = false
  }
}

function open(row?: OrganizationRow, parent?: string) {
  current.value = row
  Object.assign(draft, {
    name: row?.name ?? '',
    pid: row ? (row.parentName ? row.pid : '') : (parent ?? (roots.value.length === 1 ? roots.value[0].id : '')),
    sort: row?.sort ?? 0,
    remark: row?.remark ?? ''
  })
  show.value = true
  nextTick(() => form.value?.clearValidate())
}

async function changed(message: string) {
  show.value = false
  ElMessage.success(message)
  window.dispatchEvent(new Event(organizationChanged))
  await load()
}

async function save() {
  if (!form.value || saving.value) return
  saving.value = true
  try {
    if (!await form.value.validate().catch(() => false)) return
    const data = { ...draft, name: draft.name.trim(), remark: draft.remark.trim() }
    const result = current.value ? await updateOrganization(current.value.id, data) : await addOrganization(data)
    if (result.code !== 10000) throw new Error(result.message || '组织保存失败')
    keyword.value = ''
    duplicatesOnly.value = false
    collapsed.clear()
    await changed(current.value ? '组织已更新' : '组织已新增')
  } catch (error) {
    ElMessage.error(extractErrorMessage(error))
  } finally {
    saving.value = false
  }
}

function deleteReason(row: OrganizationRow) {
  if (!row.parentName || ['0', 'root_organization_id'].includes(row.id)) return '顶级组织或系统保留组织不能删除'
  return row.children?.length ? '请先调整下级组织的归属' : ''
}

async function remove(row: OrganizationRow) {
  if (saving.value || deleteReason(row)) return
  const confirmed = await ElMessageBox.confirm('确认删除“' + row.path + '”？有关联记录的组织不能删除。', '删除组织',
    { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }).catch(() => false)
  if (!confirmed || saving.value) return
  saving.value = true
  try {
    const result = await deleteOrganization(row.id)
    if (result.code !== 10000) throw new Error(result.message || '删除失败')
    await changed('组织已删除')
  } catch (error) {
    ElMessage.error(extractErrorMessage(error))
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.organization-manage { background: var(--el-bg-color); padding: clamp(14px, 2vw, 26px); border-radius: 12px; height: 100%; box-sizing: border-box; display: flex; flex-direction: column; min-height: 0; color: var(--el-text-color-primary); }
header, .actions, .filters, .name { display: flex; align-items: center; }
header { justify-content: space-between; gap: 12px; flex-wrap: wrap; }
h2 { margin: 0; font-size: 20px; }
h2 span { display: inline-block; background: var(--el-color-primary-light-9); color: var(--el-color-primary); padding: 3px 10px; border-radius: 14px; font-size: 13px; vertical-align: middle; }
p { margin: 6px 0 0; color: var(--el-text-color-regular); font-size: 13px; line-height: 1.6; }
.filters { flex-wrap: wrap; gap: 10px; margin: 18px 0; color: var(--el-text-color-secondary); font-size: 13px; }
.filters .el-input { width: min(340px,100%); }
.directory { overflow: auto; min-height: 0; border: 1px solid var(--el-border-color-lighter); border-radius: 8px; }
.columns { display: grid; grid-template-columns: minmax(210px, 1.3fr) minmax(110px, .7fr) minmax(145px, 1fr) 165px; align-items: center; gap: 12px; padding: 12px 16px; font-size: 14px; overflow-wrap: anywhere; }
.head { position: sticky; top: 0; background: var(--el-fill-color-light); color: var(--el-text-color-regular); z-index: 1; }
.org-row { border-top: 1px solid var(--el-border-color-lighter); }
.org-row:hover { background: var(--el-fill-color-lighter); }
.org-row .actions { justify-content: flex-end; }
.head strong:last-child { text-align: right; }
.name { padding-left: min(36%, calc(18px * var(--depth))); gap: 6px; }
.name b { font-weight: 550; }
.name i, .toggle { flex: 0 0 18px; }
.name i { height: 5px; background: radial-gradient(circle, var(--el-border-color-darker) 2px, transparent 3px); }
.toggle { cursor: pointer; background: transparent; border: none; padding: 0; color: var(--el-color-primary); font-size: 18px; }
code { color: var(--el-text-color-regular); font: 13px/1.45 Consolas, monospace; overflow-wrap: anywhere; }
@media (max-width: 980px) {
  .columns { grid-template-columns: 1fr auto; gap: 6px; padding: 12px; }
  .head { display: none; }
  .name { grid-column: 1 / -1; }
  .parent, code { font-size: 12px; grid-column: 1; color: var(--el-text-color-regular); }
  .parent::before { content: '上级　'; }
  code::before { content: '标识　'; }
  .org-row .actions { grid-column: 2; grid-row: 2 / 4; }
}
@media (max-width: 520px) {
  .org-row .actions { grid-row: auto; grid-column: 1 / -1; }
  .name { padding-left: min(12%, calc(10px * var(--depth))); }
}
</style>
