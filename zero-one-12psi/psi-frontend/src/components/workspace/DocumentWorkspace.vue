<script setup lang="ts">
import { computed, inject, nextTick, onBeforeUnmount, onDeactivated, onActivated, provide, ref, shallowRef } from 'vue'
import { createMemoryHistory, createRouter, onBeforeRouteLeave, onBeforeRouteUpdate, useRouter,
  type Router, type LocationQuery, type RouteLocationRaw } from 'vue-router'
import { ArrowLeft } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { applicationRouterKey, documentNavigationKey, type ReturnHandler } from '@/composables/useDocumentNavigation'
import { useUserStore } from '@/stores/user'
import DocumentLayer from './DocumentLayer.vue'
import RoutePageBoundary from '@/components/RoutePageBoundary.vue'

type Crumb = { label: string; select: () => Promise<boolean> }
const props = defineProps<{ trail?: Crumb[]; parentPath?: string; returnTo?: () => Promise<boolean>; depth?: number }>()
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

type Bookmark = { path: string; key: string; id: string }
const destinations: Record<string, string> = {
  '/purchase-booking-report': 'order', '/purchase-order-report': 'receipt',
  '/sales-booking': 'orderId', '/sales-order-report': 'sale',
  '/payment-order': 'payment', '/payment-order-report': 'payment',
  '/receipt-order': 'receipt', '/receipt-order-report': 'receipt'
}
function title(label: unknown) {
  return String(label || '上一步').replace(/报表$/, '')
}
const crumbs = computed(() => [...(props.trail || []), {
  label: title(router.currentRoute.value.meta.label), select: back
}])
// Store only a focus ID. Never replay a command, query string or pre-filled payment.
function bookmarkKey() {
  try {
    const login = localStorage.getItem('psi.loginInstance')
    if (login) return 'psi.revisit:' + JSON.stringify([login, sessionStorage.getItem('psi.tradeActor'),
      sessionStorage.getItem('psi.tradeFrame'), appRouter.currentRoute.value.path])
  } catch { /* Optional browser storage */ }
}
const slot = bookmarkKey()
function valid(mark?: Bookmark): mark is Bookmark {
  return !!mark && Object.prototype.hasOwnProperty.call(destinations, mark.path) && destinations[mark.path] === mark.key &&
    typeof mark.id === 'string' && /^[a-zA-Z0-9_-]{1,80}$/.test(mark.id)
}
function readMark() {
  if (!slot || props.returnTo) return
  try {
    const saved = JSON.parse(sessionStorage.getItem(slot) || 'null')
    if (saved?.until > Date.now() && valid(saved.mark)) return saved.mark as Bookmark
    sessionStorage.removeItem(slot)
  } catch { /* Invalid or disabled storage */ }
}
const last = ref<Bookmark | undefined>(readMark())
function forget() {
  last.value = undefined
  try { if (slot) sessionStorage.removeItem(slot) } catch { /* optional */ }
}
function remember(route: { path: string; query: LocationQuery }) {
  if (!slot || slot !== bookmarkKey()) return
  const key = destinations[route.path]
  const id = route.query[key]
  if (typeof id !== 'string') return
  const mark = { path: route.path, key, id }
  if (!valid(mark)) return
  try {
    sessionStorage.setItem(slot, JSON.stringify({ mark, until: Date.now() + 3600000 }))
  } catch { /* optional */ }
}
async function reopen() {
  const mark = last.value
  if (!valid(mark) || slot !== bookmarkKey()) return forget()
  try {
    await open({ path: mark.path, query: { [mark.key]: mark.id } })
  } catch { ElMessage.warning('暂时无法打开，请在单据列表中核对') }
}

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
  forget()
  if (props.returnTo) remember(router.currentRoute.value)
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
  return leaveChild()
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
    last.value = undefined
    remember(scope.currentRoute.value)
    scope.afterEach((to, from, problem) => {
      if (!problem && scope === panel.value) remember(to)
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
  <aside v-if="last && !panel" class="resume-link">
    上次查看的{{ title(appRouter.resolve(last.path).meta.label) }}
    <el-button type="primary" link :loading="loading" @click="reopen">继续查看</el-button>
    <el-button link @click="forget">忽略</el-button>
  </aside>
  <div ref="page" v-show="!panel" class="source-page" :aria-busy="loading"><slot /></div>
  <section v-if="panel" class="linked-document" aria-label="关联单据">
    <nav class="doc-path" aria-label="单据路径">
      <template v-for="(item, i) in crumbs" :key="i">
        <button type="button" @click="item.select">{{ item.label }}</button>
        <span aria-hidden="true">›</span>
      </template>
      <strong aria-current="page">{{ title(panel.currentRoute.value.meta.label) }}</strong>
    </nav>
    <header class="source-link">
      <el-button :icon="ArrowLeft" @click="back">返回上一步</el-button>
    </header>
    <RoutePageBoundary>
      <DocumentLayer :scope="panel" v-slot="{ component }">
        <DocumentWorkspace :trail="crumbs" :parent-path="router.currentRoute.value.path" :return-to="back" :depth="(depth || 0) + 1">
          <component :is="component" />
        </DocumentWorkspace>
      </DocumentLayer>
    </RoutePageBoundary>
  </section>
</template>

<style scoped>
.doc-path, .resume-link {
  display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
  margin-bottom: 10px; font-size: 13px; color: var(--el-text-color-regular);
}
.resume-link { background: var(--el-color-primary-light-9); padding: 6px 12px; border-radius: 8px; }
.doc-path button { background: transparent; border: none; color: var(--el-color-primary); padding: 5px; cursor: pointer; }
.doc-path button:hover { text-decoration: underline; }
.linked-document:has(.linked-document) > .doc-path { display: none; }
.source-page { display: contents; }
.linked-document { min-width: 0; }
.source-link { display: flex; align-items: center; gap: 14px; margin-bottom: 12px; }
.linked-document:has(.linked-document, .document-panel:not([style*="display: none"])) > .source-link { display: none; }
</style>
