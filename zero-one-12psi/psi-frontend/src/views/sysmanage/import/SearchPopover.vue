<template>
  <form class="archive-filters" @submit.prevent="emit('search')">
    <el-input v-model="filters.templateName" aria-label="模板名称" placeholder="模板名称" clearable />
    <el-input v-model="filters.saveType" aria-label="存储方式" placeholder="存储方式" clearable />
    <el-select v-model="filters.businessType" aria-label="关联业务" placeholder="全部业务" clearable>
      <el-option v-for="item in templates" :key="item.type" :value="item.type" :label="item.name + '管理'" />
    </el-select>
    <el-select v-model="filters.status" aria-label="业务启用状态" placeholder="全部状态" clearable>
      <el-option label="已启用" :value="1" />
      <el-option label="已停用" :value="0" />
    </el-select>
    <el-button native-type="submit" type="primary" plain>查询</el-button>
    <el-button @click="reset">重置</el-button>
  </form>
</template>

<script setup lang="ts">
import { templates } from './businessTemplates'
import type { PageRequest } from '@/apis/sysmanage/import/type'

const filters = defineModel<PageRequest>({ required: true })
const emit = defineEmits<{ search: [] }>()
function reset() {
  filters.value = {}
  emit('search')
}
</script>

<style scoped>
.archive-filters { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.el-input, .el-select { width: 140px; }
.el-button { margin: 0; }
</style>
