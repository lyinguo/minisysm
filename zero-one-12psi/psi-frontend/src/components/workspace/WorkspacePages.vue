<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import DocumentWorkspace from './DocumentWorkspace.vue'
import RoutePageBoundary from '@/components/RoutePageBoundary.vue'
import { provideTabMemory } from '@/composables/useTabMemory'
import { entryPages, salesReturnPages, useTabStore } from '@/stores/tab'

const route = useRoute()
const store = useTabStore()
provideTabMemory()
const viewport = ref<HTMLElement>()
const offsets = new Map<string, { address: string; top: number; left: number }>()
// 只保留可安全恢复的页面。带单据定位参数的链接、权限、结算和审核页面重新读取。
const cacheable = new Set([
  '/customer-manage',
  '/supplier-manage',
  '/product-manage',
  '/warehouse-manage',
  '/fund-account',
  '/inventory-query',
  '/batch-query',
  '/serial-query',
  '/purchase-booking-report',
  '/purchase-order-report',
  '/sales-booking-report',
  '/sales-order-report',
  ...entryPages
])
// The active editor handles its own deep link; saving must not remount its list.
const editorPages = new Set([
  ...salesReturnPages, '/purchase-return', '/purchase-return-report',
  '/payment-order', '/payment-order-report', '/receipt-order', '/receipt-order-report'
])
const listLimit = 8
const recent = ref<{ path: string; version: number }[]>([])
const retained = computed(() => recent.value.filter((item) => store.getTabIndex(item.path) >= 0))
const activeCached = computed(() => retained.value.some((item) => item.path === route.path))

watch(
  () => store.tabs.map((tab) => tab.path),
  (paths) => {
    recent.value = recent.value.filter((item) => paths.includes(item.path))
    for (const path of offsets.keys()) {
      if (path !== store.indexPath && !paths.includes(path)) offsets.delete(path)
    }
  }
)

watch(
  [() => route.fullPath, () => store.viewKey],
  ([fullPath, version], previous, invalidate) => {
    const path = route.path
    const oldAddress = previous[0] ?? ''
    const oldPath = oldAddress.split(/[?#]/)[0]
    // 退货页自行处理来源和草稿参数，保存、关闭弹窗时保留当前视图和滚动位置。
    if (editorPages.has(path) && path === oldPath && version === previous[1]) return
    if (oldPath && viewport.value && oldPath !== path) {
      offsets.set(oldPath, {
        address: oldAddress,
        top: viewport.value.scrollTop,
        left: viewport.value.scrollLeft
      })
    }
    if (oldPath === path || version !== previous[1]) offsets.delete(path)
    const others = recent.value.filter((item) => item.path !== path)
    if (cacheable.has(path) && fullPath === path) {
      const cached = recent.value.find((item) => item.path === path)
      others.push(cached && version === previous[1] ? cached : { path, version })
    }
    const entries = others.filter((item) => entryPages.has(item.path))
    const lists = others.filter((item) => !entryPages.has(item.path))
    recent.value = [...entries, ...lists.slice(-listLimit)]

    // 对应完整地址恢复位置。异步列表填充后再定位，用户开始滚动即停止。
    const saved = offsets.get(path)
    let cancelled = false
    let dispose = () => {}
    invalidate(() => {
      cancelled = true
      dispose()
    })
    void nextTick(() => {
      const el = viewport.value
      if (cancelled || !el || route.fullPath !== fullPath) return
      if (!saved || saved.address !== fullPath) {
        el.scrollTop = el.scrollLeft = 0
        return
      }
      function restore() {
        if (cancelled || !el || route.fullPath !== fullPath) return
        el.scrollTop = saved!.top
        el.scrollLeft = saved!.left
        if (Math.abs(el.scrollTop - saved!.top) < 1 && Math.abs(el.scrollLeft - saved!.left) < 1)
          dispose()
      }
      const observer = new MutationObserver(restore)
      const events = ['wheel', 'touchstart', 'pointerdown', 'keydown']
      const stop = () => dispose()
      const timer = window.setTimeout(stop, 2500)
      dispose = () => {
        observer.disconnect()
        window.clearTimeout(timer)
        events.forEach((event) => el.removeEventListener(event, stop))
      }
      if (saved.top || saved.left) {
        events.forEach((event) => el.addEventListener(event, stop, { passive: true }))
        observer.observe(el, { childList: true, subtree: true })
      }
      restore()
    })
  },
  { immediate: true }
)
</script>

<template>
  <div ref="viewport" class="routerPage">
    <router-view v-slot="{ Component, route: page }">
      <!-- 每个缓存只属于一个打开的标签，关闭标签时释放对应的组件和监听器。 -->
      <KeepAlive v-for="item in retained" :key="item.path + ':' + item.version">
        <RoutePageBoundary v-if="page.path === item.path">
          <DocumentWorkspace><component :is="Component" /></DocumentWorkspace>
        </RoutePageBoundary>
      </KeepAlive>
      <RoutePageBoundary
        v-if="!activeCached"
        :key="(editorPages.has(page.path) ? page.path : page.fullPath) + ':' + store.viewKey"
      >
        <DocumentWorkspace><component :is="Component" /></DocumentWorkspace>
      </RoutePageBoundary>
    </router-view>
  </div>
</template>

<style scoped>
.routerPage {
  position: relative;
  padding: 20px var(--psi-gutter) 24px;
  overflow: auto;
  box-sizing: border-box;
  flex: 1;
  min-height: 0;
  min-width: 0;
}

@media (max-width: 720px) {
  .routerPage {
    padding: 12px;
  }
}
</style>
