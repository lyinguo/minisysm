<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { QuestionFilled, Bell, List, Grid } from '@element-plus/icons-vue'
import { workspaceSettings } from '@/composables/useBusinessSettings'
import { relatedAction } from '@/utils/workflowGuide'
import { deskLinks } from '@/utils/workspaceActions'
import { pageLabel } from '@/utils/documentTasks'
import { navigationEntries, usageGuide } from '@/utils/workspaceNavigation'
import { useUserStore } from '@/stores/user'
const route = useRoute()
const router = useRouter()
const user = useUserStore()
const dashboard = computed(() => route.path === '/dashboard')
const dateLabel = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric',
  month: 'long',
  day: 'numeric',
  weekday: 'long'
}).format(new Date())
const entries = computed(() =>
  navigationEntries(user.menus || [], (path) => {
    const match = router.resolve(path)
    return match.matched.length > 0 && match.name !== 'NotFound'
  })
)
const allowed = computed(() => new Set(entries.value.map(entry => entry.path)))
const links = computed(() => Object.keys(route.query).length ? [] : deskLinks(route.path, allowed.value))
const relatedPage = computed(() => {
  const action = relatedAction(route.path, allowed.value)
  return links.value.some(item => item.path === action?.path) ? undefined : action
})
const nextAction = computed(() => {
  if (Object.keys(route.query).length) return
  const options: Record<string, { path: string; label: string }> = {
    '/purchase-order': { path: '/purchase-booking-report', label: '已有采购订单？按订单收货' },
    '/sales-order': { path: '/sales-booking-report', label: '已有销售订单？按订单发货' },
    '/report/purchase/detail': { path: '/report/purchase/order-followup', label: '查订单到货进度' },
    '/report/sales/detail': { path: '/report/sales/order-followup', label: '查订单发货进度' }
  }
  const option = options[route.path]
  if (option && entries.value.some(entry => entry.path === option.path)) return option
})
const open = ref(false)
const more = ref(false)
const report = computed(() => route.path.startsWith('/report/'))
const alternatives = computed(() => links.value.filter(link =>
  link.path !== route.path && link.path !== nextAction.value?.path
))
const guide = computed(() => usageGuide(route.path))
const title = computed(() =>
  route.path === '/dashboard' ? '工作台' : pageLabel(route.path, String(route.meta.label || guide.value.group))
)
watch(
  () => route.fullPath,
  () => {
    open.value = more.value = false
  }
)
</script>
<template>
  <section class="page-guide" :class="{ welcome: dashboard }" aria-label="当前页面说明">
    <div class="page-guide__heading">
      <div class="page-guide__copy">
        <h1 :data-area="guide.group">{{ dashboard ? workspaceSettings.company || title : title }}</h1>
        <span v-if="dashboard" class="today">{{ dateLabel }}</span>
        <el-button v-if="nextAction" link type="primary" class="from-order"
          @click="router.push(nextAction.path)">{{ nextAction.label }} →</el-button>
      </div>
      <slot />
      <div class="page-guide__actions">
        <el-popover v-if="dashboard && workspaceSettings.notice" title="公司公告" trigger="click"
          width="min(360px, 88vw)" placement="bottom-end">
          <template #reference><el-button :icon="Bell">公告</el-button></template>
          <div class="company-notice">{{ workspaceSettings.notice }}</div>
        </el-popover>
        <el-button v-if="relatedPage" type="primary" plain :icon="List"
          @click="router.push(relatedPage.path)">{{ relatedPage.label }}</el-button>
        <el-button v-if="alternatives.length" :icon="Grid" :aria-expanded="more"
          aria-controls="desk-links" @click="more = !more; open = false">
          {{ more ? '收起业务' : '更多业务' }}
        </el-button>
        <el-button :icon="QuestionFilled" :aria-expanded="open"
          aria-controls="page-operation-guide" @click="open = !open; more = false">
          {{ open ? '收起指引' : '如何使用' }}
        </el-button>
      </div>
    </div>
    <p v-if="report" class="report-summary">{{ guide.summary }}</p>
    <nav v-if="more" id="desk-links" class="desk-links" aria-label="切换业务办理方式">
      <button v-for="item in alternatives" :key="item.path" type="button"
        @click="router.push(item.path)">{{ item.label }}</button>
    </nav>
    <div v-if="open" id="page-operation-guide" class="page-guide__instructions">
      <p v-if="!report && !dashboard">{{ guide.summary }}</p>
      <ol>
        <li v-for="step in guide.steps" :key="step">{{ step }}</li>
      </ol>
      <p v-if="guide.note" class="page-guide__note">{{ guide.note }}</p>
    </div>
  </section>
</template>
<style scoped>
.desk-links {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 10px;
  padding: 4px;
  background: var(--el-fill-color-light);
  border-radius: 10px;
}
.desk-links button {
  flex: 1 0 auto;
  padding: 8px 12px;
  border: 0;
  border-radius: 7px;
  font: inherit;
  font-size: 13px;
  color: var(--el-text-color-regular);
  background: transparent;
  cursor: pointer;
}
.desk-links button:hover, .desk-links button:focus-visible {
  color: var(--el-color-primary);
  background: var(--el-bg-color);
}
.page-guide {
  flex: none;
  padding: 14px var(--psi-gutter) 0;
  color: var(--psi-ink);
}
.page-guide__heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
  flex-wrap: wrap;
}
.page-guide__copy {
  min-width: 0;
}
.from-order {
  padding: 0;
  font-size: inherit;
  vertical-align: baseline;
}
.page-guide__actions {
  display: flex;
  gap: 9px;
  flex-wrap: wrap;
  max-width: 100%;
}
.page-guide__actions .el-button {
  height: 32px;
  font-size: 13px;
  margin: 0;
}
h1 {
  font-size: 21px;
  font-weight: 670;
  line-height: 1.38;
  margin: 0;
  overflow-wrap: anywhere;
}
p {
  font-size: 13px;
  line-height: 1.65;
  color: var(--el-text-color-regular);
}
.page-guide__copy h1[data-area] {
  display: flex;
  align-items: center;
  gap: 9px;
}
.page-guide__copy h1[data-area]::before {
  content: '';
  background: var(--area, var(--psi-accent));
  width: 5px;
  height: 0.9em;
  border-radius: 4px;
  max-width: 100%;
}
h1[data-area="采购管理"] { --area: #356bc2; }
h1[data-area="销售管理"] { --area: #09816c; }
h1[data-area="资金管理"] { --area: #9856bd; }
h1[data-area="仓库管理"] { --area: #bb6b13; }
h1[data-area="报表查询"] { --area: #5362bd; }
.page-guide__instructions {
  background: white;
  border: 1px solid var(--psi-border);
  border-radius: 12px;
  margin-top: 12px;
  padding: 14px 18px;
  max-height: min(30vh, 260px);
  overflow: auto;
}
ol {
  padding-left: 20px;
  display: grid;
  gap: 7px;
  font-size: 13px;
}
.page-guide__note {
  margin-top: 12px;
  border-left: 3px solid #d48a19;
  padding: 7px 10px;
  background: #fff8e8;
  color: #744807;
}
.welcome {
  padding: 0;
}

.page-guide__copy {
  display: flex;
  align-items: center;
  gap: 5px 14px;
  flex-wrap: wrap;
}
.today { color: var(--psi-muted); font-size: 13px; }
.company-notice { white-space: pre-wrap; overflow-wrap: anywhere; max-height: 45vh; overflow: auto; }
.report-summary, .page-guide__instructions p + ol { margin-top: 6px; }
@media (max-width: 760px) {
  .page-guide__actions { gap: 6px; }
  .page-guide__actions .el-button { padding: 6px 8px; }
  .today { display: none; }
  h1 { font-size: 18px; }
  .desk-links { max-height: 25vh; overflow-y: auto; }
}
</style>
