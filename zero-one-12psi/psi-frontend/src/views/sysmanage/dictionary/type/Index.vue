<template>
  <DictionaryPanel title="字典类型" :page="page" :loading="loading" :error="error"
    @search="search" @reset="reset()" @refresh="load()" @paginate="paginate" @add="handleAdd">
    <template #filters>
      <el-form-item label="类型名称">
        <el-input v-model="filters.name" placeholder="输入类型名称" clearable />
      </el-form-item>
      <el-form-item label="类型编码">
        <el-input v-model="filters.code" placeholder="输入类型编码" clearable />
      </el-form-item>
    </template>
    <template #default="{ compact }">
      <el-table-column prop="name" label="类型名称" :min-width="compact ? 100 : 158">
        <template #default="{ row }">
          <span class="row-name">{{ row.name }}</span>
          <div v-if="compact" class="row-meta">
            <div>编码　{{ row.code }}</div>
            <div v-if="row.remark">{{ row.remark }}</div>
          </div>
        </template>
      </el-table-column>
      <el-table-column v-if="!compact" prop="code" label="类型编码" min-width="170">
        <template #default="{ row }"><span class="row-code">{{ row.code }}</span></template>
      </el-table-column>
      <el-table-column v-if="!compact" prop="remark" label="备注" min-width="152">
        <template #default="{ row }">{{ row.remark || '—' }}</template>
      </el-table-column>
      <el-table-column label="操作" align="center" :width="compact ? 109 : 208" :fixed="compact ? false : 'right'">
        <template #default="{ row }">
          <div class="row-actions">
            <el-button link type="primary" @click="emit('view', row.id)">查看字典项</el-button>
            <el-button link type="primary" @click="handleEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="handleDelete(row)">删除</el-button>
          </div>
        </template>
      </el-table-column>
    </template>
  </DictionaryPanel>
  <CreateDialog v-model:visible="dialogVisible" :form-data="currentFormData" :mode="dialogMode" @save="handleSave" />
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getDictionaryTypeList, addDictionaryType, updateDictionaryType, deleteDictionaryType } from '@/apis/sysmanage/dictionary'
import type { DictionTypeDTO } from '@/apis/sysmanage/dictionary/type'
import { extractErrorMessage } from '@/apis/utils/jsonResponse'
import DictionaryPanel from '../DictionaryPanel.vue'
import { useDictionaryPage } from '../useDictionaryPage'
import CreateDialog from './CreateDialog.vue'

const emit = defineEmits<{ changed: [deletedId?: string]; view: [id: string] }>()
const { filters, page, loading, error, search, reset, load, paginate } = useDictionaryPage<DictionTypeDTO>(getDictionaryTypeList)
const dialogVisible = ref(false)
const dialogMode = ref<'add' | 'edit'>('add')
const currentFormData = ref<DictionTypeDTO>()

function handleAdd() {
  dialogMode.value = 'add'
  currentFormData.value = undefined
  dialogVisible.value = true
}

function handleEdit(row: DictionTypeDTO) {
  dialogMode.value = 'edit'
  currentFormData.value = { ...row }
  dialogVisible.value = true
}

function handleSave(data: DictionTypeDTO) {
  const done = () => {
    dialogVisible.value = false
    ElMessage.success('字典类型已保存')
    emit('changed')
    load()
  }
  const fail = (err: unknown) => ElMessage.error(extractErrorMessage(err))
  if (dialogMode.value === 'add') addDictionaryType(data, done, fail)
  else if (data.id) updateDictionaryType(data.id, data, done, fail)
  else ElMessage.error('缺少类型编号，请刷新后重试')
}

async function handleDelete(row: DictionTypeDTO) {
  if (!row.id) return
  const confirmed = await ElMessageBox.confirm(
    `确定删除“${row.name}”吗？类型下还有字典项时无法删除。`,
    '删除字典类型', { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
  ).catch(() => false)
  if (!confirmed) return
  deleteDictionaryType(row.id, () => {
    ElMessage.success('字典类型已删除')
    emit('changed', row.id)
    load()
  }, err => ElMessage.error(extractErrorMessage(err)))
}
</script>
