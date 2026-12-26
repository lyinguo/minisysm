<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { QuestionFilled, Calendar, List, Tickets } from '@element-plus/icons-vue'
import LogisticsArt from './LogisticsArt.vue'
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
const guide = computed(() => usageGuide(route.path))
const title = computed(() =>
  route.path === '/dashboard' ? '工作台' : pageLabel(route.path, String(route.meta.label || guide.value.group))
)
watch(
  () => route.path,
  () => {
    open.value = false
  }
)
</script>
<template>
  <section class="page-guide" :class="{ welcome: dashboard }" aria-label="当前页面说明">
    <div class="page-guide__heading">
      <LogisticsArt v-if="dashboard" class="welcome-art" />
      <div class="page-guide__copy">
        <template v-if="dashboard">
          <div class="today">
            <el-icon><Calendar /></el-icon>{{ dateLabel }}
          </div>
          <h1>欢迎回来，{{ user.user?.username || '用户' }}</h1>
        </template>
        <template v-else>
          <h1 :data-area="guide.group">{{ title }}</h1>
          <p>{{ guide.summary }}
            <el-button v-if="nextAction" link type="primary" class="from-order"
              @click="router.push(nextAction.path)">{{ nextAction.label }} →</el-button>
          </p>
        </template>
      </div>
      <div class="page-guide__actions">
        <el-button v-if="dashboard" class="task-entry" type="primary" :icon="Tickets"
          @click="router.push('/work-tasks')">查看任务表</el-button>
        <el-button
          v-if="relatedPage"
          type="primary"
          plain
          :icon="List"
          @click="router.push(relatedPage.path)"
          >{{ relatedPage.label }}</el-button
        >
        <el-button
          :icon="QuestionFilled"
          :aria-expanded="open"
          aria-controls="page-operation-guide"
          @click="open = !open"
          >{{ open ? '收起指引' : '如何使用' }}</el-button
        >
      </div>
    </div>
    <nav v-if="links.length" class="desk-links" aria-label="切换业务办理方式">
      <button v-for="item in links" :key="item.path" type="button"
        :aria-current="route.path === item.path ? 'page' : undefined"
        :disabled="route.path === item.path" @click="router.push(item.path)">
        {{ item.label }}
      </button>
    </nav>
    <div v-if="open" id="page-operation-guide" class="page-guide__instructions">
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
.desk-links [aria-current="page"], .desk-links button:disabled {
  background: var(--el-color-primary);
  color: white;
  font-weight: 600;
  cursor: default;
}
.page-guide {
  flex: none;
  padding: 22px var(--psi-gutter) 0;
  color: var(--psi-ink);
}
.page-guide__heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 22px;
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
  flex: none;
}
.page-guide__actions .el-button {
  height: 35px;
  font-size: 13px;
  margin: 0;
}
h1 {
  font-size: 23px;
  font-weight: 670;
  line-height: 1.38;
  margin: 0 0 5px;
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
  flex: none;
}
h1[data-area="采购管理"] { --area: #356bc2; }
h1[data-area="销售管理"] { --area: #09816c; }
h1[data-area="资金管理"] { --area: #9856bd; }
h1[data-area="仓库管理"] { --area: #bb6b13; }
h1[data-area="报表查询"] { --area: #5362bd; }
.page-guide__copy p { font-size: 14px; }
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
.welcome .page-guide__heading {
  position: relative;
  overflow: hidden;
  padding: 17px 24px;
  flex-direction: column;
  align-items: flex-start;
  gap: 12px;
  border: 1px solid #d1e8e4;
  border-radius: 16px;
  background: linear-gradient(108deg, #f5fcfa 8%, #e5f6f2 52%, #ceede7 100%);
}
.welcome .page-guide__copy,
.welcome .page-guide__actions {
  position: relative;
  max-width: 60%;
}
.welcome h1 {
  margin: 6px 0 0;
  font-size: 23px;
}
.today {
  color: #42786f;
  font-size: 13px;
  font-weight: 500;
  display: flex;
  align-items: center;
  gap: 8px;
}
.today .el-icon {
  font-size: 16px;
}
.welcome-art {
  position: absolute;
  height: 112%;
  width: 48%;
  right: 2%;
  top: 0;
}
.welcome .el-button.is-plain {
  background: #fff;
  border-color: #90cbbf;
}
.welcome .el-button.is-plain:hover {
  background: var(--psi-accent);
}
@media (max-width: 860px) {
  .welcome .page-guide__heading {
    padding: 20px;
  }
  .welcome .page-guide__actions {
    max-width: none;
  }
  .welcome-art {
    height: 80%;
    top: -3%;
    right: 0;
    width: 38%;
  }
}
@media (max-width: 720px) {
  .page-guide {
    padding: 14px var(--psi-gutter) 0;
  }
  .page-guide__heading {
    align-items: flex-start;
    flex-wrap: wrap;
    gap: 10px;
  }
  h1 {
    font-size: 20px;
  }
  .page-guide__copy p {
    font-size: 13px;
  }
  .page-guide__actions {
    max-width: 100%;
    gap: 6px;
  }
  .page-guide__actions .el-button {
    padding-inline: 9px;
    font-size: 12px;
  }
  .welcome {
    padding: 0;
  }
  .welcome .page-guide__heading {
    padding: 16px;
    gap: 15px;
  }
  .welcome h1 {
    font-size: 20px;
  }
  .welcome-art {
    height: 68%;
    right: -12px;
    width: 44%;
  }
  .welcome .page-guide__actions .el-button {
    padding-inline: 7px;
  }
  .today {
    font-size: 11px;
    gap: 4px;
  }
}
</style>
