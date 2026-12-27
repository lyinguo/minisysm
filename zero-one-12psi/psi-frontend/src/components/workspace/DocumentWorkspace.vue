<script setup lang="ts">
import { inject, nextTick, onBeforeUnmount, onDeactivated, onActivated, provide, ref, shallowRef } from 'vue'
import { createMemoryHistory, createRouter, onBeforeRouteLeave, onBeforeRouteUpdate, useRouter,
  type Router, type RouteLocationRaw } from 'vue-router'
import { ArrowLeft } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { applicationRouterKey, documentNavigationKey, type ReturnHandler } from '@/composables/useDocumentNavigation'
import { useUserStore } from '@/stores/user'
import DocumentLayer from './DocumentLayer.vue'
import RoutePageBoundary from '@/components/RoutePageBoundary.vue'

const props = defineProps<{ parentPath?: string; returnTo?: () => Promise<boolean>; depth?: number }>()
const router = useRouter()
const appRouter = inject(applicationRouterKey, router)
provide(applicationRouterKey, appRouter)
const panel = shallowRef<Router>()
const page = ref<HTMLElement>()
const loading = ref(false)
let active = true
let request = 0
let resume: ReturnHandler | undefined
let previous: HTMLElement | null = null
let scroll = 0

function release() {
  request++
  loading.value = false
  resume = undefined
  previous = null
  panel.value = undefined
}
onActivated(() => { active = true })
onDeactivated(() => { active = false; release() })
onBeforeUnmount(() => { active = false; release() })

async function finish(scope: Router) {
  if (scope !== panel.value) return
  const callback = resume
  const focus = previous
  release()
  await nextTick()
  if (!active) return
  const viewport = page.value?.closest('.routerPage')
  if (viewport) viewport.scrollTop = scroll
  if (focus?.isConnected) focus.focus({ preventScroll: true })
  try {
    await callback?.()
  } catch {
    ElMessage.warning('单据已关闭，请刷新原单核对最新状态')
  }
}

// Run the child's real leave guards, including dirty checks, before closing the layer.
async function leaveChild() {
  const child = panel.value
  if (!child) return true
  const failure = await child.replace('/_return')
  if (failure) return false
  await finish(child)
  return true
}
onBeforeRouteLeave(leaveChild)
onBeforeRouteUpdate(leaveChild)
async function back() {
  await leaveChild()
  return true
}

async function open(target: RouteLocationRaw, onReturn?: ReturnHandler) {
  if (!active || loading.value || panel.value) return
  const user = useUserStore()
  if (!user.getToken || user.followupOnly) {
    ElMessage.warning('当前账号无权打开此单据')
    throw new Error('无权打开此单据')
  }
  const resolved = appRouter.resolve(target)
  const record = resolved.matched.at(-1)
  const component = record?.components?.default
  if (!record || !component || record.name === 'NotFound' || record.redirect ||
      !/^\/(purchase|sales|payment|receipt|transfer|other|inventory|writeoff)-/.test(resolved.path)) {
    return appRouter.push(target)
  }
  if ((props.depth || 0) >= 8) throw new Error('请先返回上一级单据')
  const seq = ++request
  loading.value = true
  const parent = router.currentRoute.value.fullPath
  try {
    // A memory-only location lets an existing form keep its own route watchers and
    // guards without navigating the browser, creating a tab, or changing the source URL.
    const scope = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: resolved.path, name: record.name, meta: record.meta, component },
        { path: '/_return', component: { render: () => null } }
      ]
    })
    const failure = await scope.replace(resolved.fullPath)
    if (failure) return failure
    if (!active || seq !== request || parent !== router.currentRoute.value.fullPath) return
    // A focused report clears the selected record when it closes. Filters and
    // return hints may remain, but the underlying report is not a new destination.
    const focus = ['sale', 'receipt', 'order'].find(key => resolved.query[key] && resolved.path.endsWith('-report'))
    scope.afterEach((to, from, problem) => {
      if (!problem && focus && to.path === from.path && from.query[focus] && !to.query[focus])
        void finish(scope)
    })
    const viewport = page.value?.closest('.routerPage')
    scroll = viewport?.scrollTop || 0
    previous = document.activeElement instanceof HTMLElement ? document.activeElement : null
    resume = onReturn
    panel.value = scope
    await nextTick()
    if (viewport && panel.value === scope) viewport.scrollTop = 0
  } finally {
    if (request === seq) loading.value = false
  }
}

provide(documentNavigationKey, Object.assign(open, {
  inPlace: true,
  embedded: !!props.returnTo,
  parentPath: props.parentPath || '',
  back: props.returnTo || (async () => false)
}))
</script>

<template>
  <div ref="page" v-show="!panel" class="source-page" :aria-busy="loading"><slot /></div>
  <section v-if="panel" class="linked-document" aria-label="关联单据">
    <header class="source-link">
      <el-button :icon="ArrowLeft" @click="back">返回上一步</el-button>
      <strong>{{ panel.currentRoute.value.meta.label }}</strong>
    </header>
    <RoutePageBoundary>
      <DocumentLayer :scope="panel" v-slot="{ component }">
        <DocumentWorkspace :parent-path="router.currentRoute.value.path" :return-to="back" :depth="(depth || 0) + 1">
          <component :is="component" />
        </DocumentWorkspace>
      </DocumentLayer>
    </RoutePageBoundary>
  </section>
</template>

<style scoped>
.source-page { display: contents; }
.linked-document { min-width: 0; }
.source-link { display: flex; align-items: center; gap: 14px; margin-bottom: 12px; }
.linked-document:has(.linked-document, .document-panel:not([style*="display: none"])) > .source-link { display: none; }
</style>
