<template>
  <div class="user-search-container" @keydown.enter.stop>
    <el-input v-model="keyword" clearable :placeholder="failed ? '请输入完整姓名' : '按姓名、账号或组织查找'"
      :aria-label="failed ? '完整姓名' : '查找用户'" />
    <el-alert v-if="failed" title="用户目录暂不可用，请重试或联系管理员" type="warning" :closable="false">
      <el-button @click="load">重新加载</el-button>
      <el-button v-if="allowManualName" :disabled="!keyword.trim()" @click="useName">按姓名筛选</el-button>
    </el-alert>
    <template v-else>
      <el-table v-loading="loading" :data="visible" stripe highlight-current-row
        max-height="360" empty-text="没有匹配的用户" @row-click="choose">
        <el-table-column prop="name" label="姓名" min-width="120" />
        <el-table-column prop="username" label="登录账号" min-width="140" />
        <el-table-column prop="deptName" label="所属组织" min-width="160" />
        <el-table-column width="75">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="choose(row)">选择</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination v-if="filtered.length > size" v-model:current-page="page" :page-size="size"
        :total="filtered.length" layout="total, prev, pager, next" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import { CustomerAPI } from '@/apis/basicdata/customer'
import { buildDirectory } from '@/views/basicdata/customer/ownership'

type UserChoice = { id: string; name: string; username: string; deptName: string }
const props = defineProps<{
  pagination?: { pageIndex: number; pageSize: number }
  allowManualName?: boolean
}>()
const emit = defineEmits<{
  search: [value: { name: string } | (UserChoice & { user: string; realName: string })]
}>()

const keyword = ref('')
const users = shallowRef<UserChoice[]>([])
const loading = ref(false)
const failed = ref(false)
const page = ref(1)
const size = computed(() => props.pagination?.pageSize || 10)
const filtered = computed(() => {
  const text = keyword.value.trim().toLocaleLowerCase()
  return text ? users.value.filter(row =>
    [row.name, row.username, row.deptName].some(value => value.toLocaleLowerCase().includes(text))) : users.value
})
const visible = computed(() => filtered.value.slice((page.value - 1) * size.value, page.value * size.value))
watch(keyword, () => { page.value = 1 })

// Reports use the same limited directory as ownership pickers. Account administration is not needed.
async function load() {
  if (loading.value) return
  failed.value = false
  loading.value = true
  page.value = 1
  users.value = []
  try {
    const directory = buildDirectory(await CustomerAPI.getOwnershipOptions())
    users.value = directory.people.map(user => ({
      id: user.id, name: user.name || user.login, username: user.login,
      deptName: directory.paths.get(user.frame) || ''
    }))
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}
function choose(row: UserChoice) {
  emit('search', { ...row, realName: row.name, user: row.username })
}
function useName() {
  if (props.allowManualName && failed.value && keyword.value.trim()) emit('search', { name: keyword.value.trim() })
}
defineExpose({
  getFormData: () => ({ keyword: keyword.value }),
  resetSearch() { keyword.value = ''; page.value = 1 },
  triggerSearch() { page.value = props.pagination?.pageIndex || 1 }
})
onMounted(load)
</script>

<style scoped>
.user-search-container { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); }
</style>
