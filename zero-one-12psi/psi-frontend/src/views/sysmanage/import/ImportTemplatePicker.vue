<template>
  <div class="template-options">
    <label v-if="choices.length" class="picker">
      <span>导入模板</span>
      <el-select v-model="selected" aria-label="选择导入模板" filterable>
        <el-option value="standard" :label="standard.name + '标准模板'" />
        <el-option v-for="item in choices" :key="item.id" :value="item.id!" :label="item.templateName" />
      </el-select>
    </label>
    <p v-if="!choices.length && !failed && !loading">当前使用{{ standard.name }}标准模板</p>
    <p v-if="current?.remark">{{ current.remark }}</p>
    <p v-if="failed" role="alert">
      关联模板加载失败，仍可下载标准模板。
      <el-button link type="primary" @click="refresh">重试</el-button>
    </p>
    <div class="file-actions">
      <el-button :loading="downloading" @click="download">下载模板</el-button>
      <slot />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { linkedTemplates, downloadTemplateFile } from '@/apis/sysmanage/import'
import type { ImportTemplateList } from '@/apis/sysmanage/import/type'
import { downloadWorkbook, templates, linkedBusiness, type BusinessType } from './businessTemplates'

const props = defineProps<{ business: BusinessType }>()
const standard = computed(() => templates.find(item => item.type === props.business)!)
const choices = ref<ImportTemplateList[]>([])
const selected = ref('standard')
const current = computed(() => choices.value.find(row => row.id === selected.value))
const failed = ref(false)
const loading = ref(true)
const downloading = ref(false)
let request = 0
async function refresh() {
  const version = ++request
  failed.value = false
  loading.value = true
  try {
    const rows = await linkedTemplates(props.business, true)
    if (version !== request) return
    choices.value = rows.filter(row => row.id && row.status === 1 && linkedBusiness(row.templateCode)?.type === props.business)
  } catch {
    if (version !== request) return
    choices.value = []
    failed.value = true
  }
  loading.value = false
  if (!current.value) selected.value = 'standard'
}
onMounted(refresh)
usePageRevisit(refresh)

async function download() {
  if (downloading.value) return
  const chosen = current.value
  if (!chosen) return downloadWorkbook(standard.value)
  downloading.value = true
  try {
    await refresh()
    if (current.value?.id !== chosen.id) {
      ElMessage.warning('该模板已不可用，请重新选择')
      return
    }
    await downloadTemplateFile(chosen.id!, chosen.templateName)
  } catch {
    ElMessage.error('文件不可用，请选择标准模板或联系管理员更换文件')
  } finally {
    downloading.value = false
  }
}
</script>

<style scoped>
.template-options { margin-top: 14px; }
.picker, .file-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.picker { margin-bottom: 12px; font-weight: 500; }
.picker .el-select { min-width: 150px; flex: 1; }
.file-actions { justify-content: flex-end; }
.file-actions :deep(.el-button) { margin: 0; }
p { color: var(--psi-muted); line-height: 1.65; overflow-wrap: anywhere; margin: 0 0 12px; }
</style>
