<template>
  <DictionaryPanel title="字典项" :page="page" :loading="loading" :error="error"
    @search="search" @reset="reset()" @refresh="refresh" @paginate="paginate" @add="handleAdd">
    <template #filters>
      <el-form-item label="字典类型">
        <el-select v-model="filters.tid" placeholder="全部类型" filterable clearable>
          <el-option v-for="type in dictionaryTypes" :key="type.id" :value="type.id!" :label="type.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="字典名称">
        <el-input v-model="filters.name" placeholder="输入名称" clearable />
      </el-form-item>
      <el-form-item label="字典值">
        <el-input v-model="filters.value" placeholder="输入字典值" clearable />
      </el-form-item>
    </template>
    <template #default="{ compact }">
      <el-table-column prop="name" label="字典名称" :min-width="compact ? 100 : 144">
        <template #default="{ row }">
          <span class="row-name">{{ row.name }}</span>
          <div v-if="compact" class="row-meta">
            <div>类型　{{ row.type_name }}</div>
            <div>字典值　{{ row.value }}</div>
            <div v-if="row.remark">{{ row.remark }}</div>
          </div>
        </template>
      </el-table-column>
      <el-table-column v-if="!compact" prop="type_name" label="字典类型" min-width="142" />
      <el-table-column v-if="!compact" prop="value" label="字典值" min-width="120">
        <template #default="{ row }"><span class="row-code">{{ row.value }}</span></template>
      </el-table-column>
      <el-table-column v-if="!compact" prop="remark" label="描述" min-width="155">
        <template #default="{ row }">{{ row.remark || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" align="center" :width="compact ? 74 : 128" :fixed="compact ? false : 'right'">
        <template #default="{ row }">
          <div class="row-actions">
            <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
          </div>
        </template>
      </el-table-column>
    </template>
  </DictionaryPanel>
  <CreateDialog v-model:visible="dialogVisible" :form-data="currentFormData"
    :dictionary-types="dictionaryTypes" :mode="dialogMode" @save="handleSave" />
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getDictionaryList, addDictionary, updateDictionary, deleteDictionary } from '@/apis/sysmanage/dictionary'
import type { DictDTO, DictDetailDTO, DictionaryTypeItem } from '@/apis/sysmanage/dictionary/type'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
import DictionaryPanel from '../DictionaryPanel.vue'
import { useDictionaryPage } from '../useDictionaryPage'
import CreateDialog from './CreateDialog.vue'

defineProps<{ dictionaryTypes: DictionaryTypeItem[] }>()
const emit = defineEmits<{ refreshTypes: [] }>()
const { filters, page, loading, error, search, reset, load, paginate, applied } = useDictionaryPage<DictDTO>(getDictionaryList)
const dialogVisible = ref(false)
const dialogMode = ref<'add' | 'edit'>('add')
const currentFormData = ref<DictDetailDTO>()

function showType(tid: string) {
  return reset({ tid })
}

function refresh() {
  emit('refreshTypes')
  load()
}

function handleAdd() {
  dialogMode.value = 'add'
  currentFormData.value = { tid: filters.value.tid || '' }
  dialogVisible.value = true
}

function handleEdit(row: DictDTO) {
  dialogMode.value = 'edit'
  currentFormData.value = { ...row }
  dialogVisible.value = true
}

function handleSave(data: DictDetailDTO) {
  const save = dialogMode.value === 'add' ? addDictionary : updateDictionary
  save(data, () => {
    dialogVisible.value = false
    ElMessage.success('字典项已保存')
    load()
  }, err => ElMessage.error(extractErrorMessage(err)))
}

async function handleDelete(row: DictDTO) {
  const confirmed = await ElMessageBox.confirm(
    `确定删除“${row.type_name}”下的“${row.name}”吗？请先确认业务页面已不再使用该选项。`,
    '删除字典项', { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
  ).catch(() => false)
  if (!confirmed) return
  deleteDictionary(row.id, () => {
    ElMessage.success('字典项已删除')
    load()
  }, err => ElMessage.error(extractErrorMessage(err)))
}

function typeDeleted(id: string) {
  if (filters.value.tid === id || applied.value.tid === id) reset()
}

defineExpose({ showType, typeDeleted })
</script>
