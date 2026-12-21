<template>
  <div class="ownership" :class="{ filtering }">
    <div v-if="!filtering" class="ownership-heading">
      <strong>我方负责团队</strong>
      <el-button v-if="directory?.me" link type="primary" @click="chooseOwner(directory.me.id)">由我跟进</el-button>
    </div>
    <div v-if="!directory" class="directory-state">
      {{ loading ? '正在加载组织和用户…' : error || '请加载组织和用户资料' }}
      <el-button v-if="!loading" type="primary" link @click="$emit('retry')">重新加载</el-button>
    </div>
    <template v-else>
      <div class="fields">
        <div>
          <label v-if="!filtering">所属组织</label>
          <el-select-v2
            :model-value="organization || ''" :options="departments"
            placeholder="搜索负责部门" aria-label="所属组织" filterable clearable
            popper-class="customer-owner-options" @change="chooseOrganization"
          >
            <template #default="{ item }">
              <span class="choice" :title="item.label">{{ item.label }}</span>
              <span class="count">{{ item.count ? item.count + ' 人' : '暂无用户' }}</span>
            </template>
          </el-select-v2>
        </div>
        <div>
          <label v-if="!filtering">所属用户（跟进人）</label>
          <el-select-v2
            :model-value="ownerUser || ''" :options="people" popper-class="customer-owner-options"
            placeholder="搜索姓名或登录账号" aria-label="所属用户" filterable clearable
            no-data-text="该组织没有可选用户" @change="chooseOwner"
          >
            <template #default="{ item }">
              <span class="choice" :title="item.label">{{ item.label }}</span>
            </template>
          </el-select-v2>
        </div>
      </div>
      <div v-if="!filtering" class="hint">
        <template v-if="!directory.people.length">暂无可选跟进人，请先在「用户管理」为账号设置所属组织。</template>
        <template v-else-if="organization && !people.length">该组织暂无可用账号，请更换组织或在「用户管理」中设置。</template>
        <template v-else-if="directory.matches(organization, ownerUser)">
          由 {{ directory.paths.get(organization || '') }} 的 {{ directory.users.get(ownerUser || '')?.label }} 负责跟进。
        </template>
        <template v-else>可先选部门缩小范围，也可直接搜索跟进人，自动带出部门。{{ partner }}方联系人请填在「联系资料」。</template>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Directory } from './ownership'

const props = withDefaults(defineProps<{ directory: Directory | null; loading: boolean; error?: string; filtering?: boolean; partner?: string }>(), { partner: '客户' })
defineEmits<{ retry: [] }>()
const organization = defineModel<string>('organization')
const ownerUser = defineModel<string>('ownerUser')

const departments = computed(() => props.directory?.departments.map(item => ({
  ...item, disabled: !props.filtering && !item.count
})) ?? [])
const people = computed(() => (props.directory?.people ?? [])
  .filter(user => !organization.value || user.frame === organization.value)
  .map(user => ({
    value: user.id,
    label: organization.value ? user.label : `${user.label} · ${props.directory?.paths.get(user.frame)}`
  })))

function chooseOrganization(value?: string) {
  organization.value = value || ''
  if (!props.directory?.matches(value, ownerUser.value)) ownerUser.value = ''
}
function chooseOwner(value?: string) {
  ownerUser.value = value || ''
  const user = value && props.directory?.users.get(value)
  if (user) organization.value = user.frame
}
</script>

<style scoped>
.ownership { padding: 14px 16px; margin-bottom: 20px; background: #f5f8fe; border: 1px solid #dce6f5; border-radius: 8px; }
.filtering { padding: 0; margin: 0; background: transparent; border: 0; }
.ownership-heading { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; color: #273b59; }
.fields { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.fields label { display: block; margin-bottom: 6px; }
.fields label::before { content: '* '; color: var(--el-color-danger); }
.fields :deep(.el-select) { width: 100%; }
.choice { display: inline-block; flex: 1; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; vertical-align: middle; }
.count { margin-left: 8px; font-size: 12px; color: #697c95; }
.hint, .directory-state { margin-top: 8px; font-size: 13px; line-height: 1.55; color: #526883; }
@media (max-width: 640px) { .fields { grid-template-columns: 1fr; } }
</style>
