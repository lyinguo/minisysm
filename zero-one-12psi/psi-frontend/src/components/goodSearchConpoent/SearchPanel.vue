<template>
  <div v-if="inline" class="inline-search-form" role="search" aria-label="报表查询">
    <slot />
  </div>
  <div v-else class="search-trigger-group" role="search" aria-label="列表查询">
    <slot name="quick" />
    <el-popover
      v-if="!datesOnly"
      v-model:visible="visible"
      popper-class="searchPopover"
      :persistent="false"
      placement="bottom-start"
      trigger="click"
      :hide-after="0"
      @before-hide="emit('beforeHide')"
    >
      <div class="search-popover-body" @mousedown.stop @click.stop>
        <slot />
      </div>
      <template #reference>
        <span class="filter-trigger">
          <el-button :icon="Filter" :aria-expanded="visible" @click.stop="visible = !visible">
            {{ visible ? '收起筛选' : '更多筛选' }}
          </el-button>
        </span>
      </template>
    </el-popover>
  </div>
</template>

<script setup lang="ts">
import { Filter } from '@element-plus/icons-vue'

defineProps<{ inline?: boolean; datesOnly: boolean }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ beforeHide: [] }>()
</script>

<style scoped>
.filter-trigger { display: inline-flex; }
.search-popover-body {
  max-height: min(65vh, 560px);
  overflow: auto;
  padding: 2px 4px;
}
</style>
