<template>
  <div class="quick-lookup" role="search" :aria-label="label + '查询'">
    <el-input
      v-model="keyword" clearable :aria-label="label" :placeholder="'请输入' + label"
      @keydown.enter="submit"
    />
    <el-input
      v-if="secondLabel" v-model="secondary" clearable :aria-label="secondLabel"
      :placeholder="'请输入' + secondLabel" @keydown.enter="submit"
    />
    <el-button type="primary" :icon="Search" @click="emit('search')">搜索</el-button>
    <el-button :icon="RefreshLeft" @click="emit('reset')">重置</el-button>
  </div>
</template>

<script setup lang="ts">
import { Search, RefreshLeft } from '@element-plus/icons-vue'

defineProps<{ label: string; secondLabel?: string }>()
const keyword = defineModel<string>()
const secondary = defineModel<string>('secondary')
const emit = defineEmits<{ search: []; reset: [] }>()

function submit(event: Event) {
  if (event instanceof KeyboardEvent && event.isComposing) return
  event.preventDefault()
  emit('search')
}
</script>
