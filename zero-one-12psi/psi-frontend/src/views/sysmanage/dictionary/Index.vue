<template>
  <section class="dictionary-page area">
    <el-alert v-if="typesFailed" type="warning" :closable="false" show-icon>
      字典类型列表加载失败
      <el-button link type="primary" @click="loadDictionaryTypes">重新加载</el-button>
    </el-alert>
    <el-tabs v-model="active" class="dictionary-tabs">
      <el-tab-pane label="字典项" name="items">
        <Dictionary ref="items" :dictionary-types="dictionaryTypes" @refresh-types="loadDictionaryTypes" />
      </el-tab-pane>
      <el-tab-pane label="字典类型" name="types" lazy>
        <DictionaryType @changed="typeChanged" @view="showItems" />
      </el-tab-pane>
    </el-tabs>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Dictionary from './dictionary/Index.vue'
import DictionaryType from './type/Index.vue'
import { getDictionaryTypeNames } from '@/apis/sysmanage/dictionary'
import type { DictionaryTypeItem } from '@/apis/sysmanage/dictionary/type'

const active = ref('items')
const items = ref<InstanceType<typeof Dictionary>>()
const dictionaryTypes = ref<DictionaryTypeItem[]>([])
const typesFailed = ref(false)

function loadDictionaryTypes() {
  return getDictionaryTypeNames(data => {
    dictionaryTypes.value = data || []
    typesFailed.value = false
  }, () => { typesFailed.value = true })
}

function typeChanged(deletedId?: string) {
  if (deletedId) items.value?.typeDeleted(deletedId)
  loadDictionaryTypes()
}

function showItems(id: string) {
  active.value = 'items'
  items.value?.showType(id)
}

onMounted(loadDictionaryTypes)
</script>

<style scoped>
.dictionary-page { padding-block: 6px 16px; display: flex; flex-direction: column; }
.dictionary-page > .el-alert { flex: none; margin-top: 8px; }
.dictionary-tabs { flex: 1; min-height: 420px; display: flex; flex-direction: column; }
.dictionary-tabs :deep(.el-tabs__header) { margin: 0; }
.dictionary-tabs :deep(.el-tabs__nav-wrap) { padding-left: 0; }
.dictionary-tabs :deep(.el-tabs__nav-wrap::after) { height: 1px; background: #e5eaf1; }
.dictionary-tabs :deep(.el-tabs__item) { height: 46px; font-size: 15px; font-weight: 600; }
.dictionary-page .dictionary-tabs :deep(.el-tabs__item.is-active) { background: transparent !important; }
.dictionary-tabs :deep(.el-tabs__content) { flex: 1; min-height: 0; }
.dictionary-tabs :deep(.el-tab-pane) { height: 100%; }
@media (max-width: 960px) {
  .dictionary-tabs { min-height: 500px; }
}
@media (max-width: 640px) {
  .dictionary-tabs { min-height: 600px; }
}
</style>
