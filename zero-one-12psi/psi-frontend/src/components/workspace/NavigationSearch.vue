<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Search } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { documentTask, matchingEntries } from '@/utils/documentTasks'
import { navigationEntries } from '@/utils/workspaceNavigation'
const emit = defineEmits<{ navigate: [path: string] }>()
const router = useRouter()
const store = useUserStore()
const selected = ref<string>()
const entries = computed(() =>
  navigationEntries(store.menus || [], (path) => {
    const match = router.resolve(path)
    return match.matched.length > 0 && match.name !== 'NotFound'
  })
)
const keyword = ref('')
const results = computed(() => matchingEntries(entries.value, keyword.value))
function filterMenus(value: string) { keyword.value = value }
function navigate(path: string) {
  if (entries.value.some((entry) => entry.path === path)) emit('navigate', path)
  selected.value = undefined
}
</script>
<template>
  <el-select
    v-model="selected"
    class="navigation-search"
    filterable
    clearable
    aria-label="搜索功能"
    placeholder="搜索功能，如收货、审核、查单"
    :filter-method="filterMenus"
    @visible-change="open => { if (!open) keyword = '' }"
    no-match-text="没有匹配的功能，请换个关键词"
    no-data-text="暂无可用菜单入口"
    @change="navigate"
  >
    <template #prefix
      ><el-icon><Search /></el-icon
    ></template>
    <el-option
      v-for="entry in results"
      :key="entry.path"
      :value="entry.path"
      :label="[entry.group, entry.label].filter(Boolean).join(' / ')"
    >
      <span class="navigation-search__label">{{ entry.label }}</span
      ><span class="navigation-search__group">{{ documentTask(entry.path)?.purpose || entry.group }}</span>
    </el-option>
  </el-select>
</template>
<style scoped>
.navigation-search {
  width: clamp(260px, 24vw, 390px);
  max-width: 38vw;
}
.navigation-search :deep(.el-select__wrapper) {
  min-height: 36px;
  background: #f3f6f7;
  border-radius: 9px;
  box-shadow: none;
  font-size: 13px;
}
.navigation-search :deep(.el-select__wrapper.is-focused) {
  background: white;
  box-shadow: 0 0 0 1px var(--psi-accent) inset;
}
.navigation-search :deep(.el-select__placeholder) {
  color: #667d88;
}
.navigation-search__label {
  color: #26344a;
}
.navigation-search__group {
  color: #576e7a;
  font-size: 12px;
  margin-left: 10px;
}
@media (max-width: 720px) {
  .navigation-search {
    width: 210px;
    max-width: 42vw;
  }
}
</style>
