<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import RoutePageBoundary from '@/components/RoutePageBoundary.vue'
import { useTabStore } from '@/stores/tab'

const route = useRoute()
const store = useTabStore()
const viewport = ref<HTMLElement>()
const offsets = new Map<string, number>()
// 只保留可安全恢复的页面。带单据定位参数的链接、权限、结算和审核页面重新读取。
const cacheable = new Set([
  '/customer-manage', '/supplier-manage', '/product-manage', '/warehouse-manage', '/fund-account',
  '/inventory-query', '/batch-query', '/serial-query',
  '/purchase-booking', '/purchase-order', '/sales-booking', '/sales-order'
])
const limit = 8
const recent = ref<{ path: string; version: number }[]>([])
const retained = computed(() => recent.value.filter(item => store.getTabIndex(item.path) >= 0))
const activeCached = computed(() => retained.value.some(item => item.path === route.path))

watch(() => store.tabs.map(tab => tab.path), paths => {
  recent.value = recent.value.filter(item => paths.includes(item.path))
  for (const path of offsets.keys()) {
    if (path !== store.indexPath && !paths.includes(path)) offsets.delete(path)
  }
})

watch([() => route.fullPath, () => store.viewKey], ([fullPath, version], previous) => {
  const path = route.path
  const oldPath = previous[0]?.split(/[?#]/)[0]
  if (oldPath && viewport.value && oldPath !== path) {
    offsets.set(oldPath, viewport.value.scrollTop)
  }
  if (oldPath === path || version !== previous[1]) offsets.delete(path)
  const others = recent.value.filter(item => item.path !== path)
  if (cacheable.has(path) && fullPath === path) {
    const cached = recent.value.find(item => item.path === path)
    others.push(cached && version === previous[1] ? cached : { path, version })
  }
  recent.value = others.slice(-limit)
  void nextTick(() => {
    if (viewport.value && route.fullPath === fullPath) viewport.value.scrollTop = offsets.get(path) || 0
  })
}, { immediate: true })
</script>

<template>
  <div ref="viewport" class="routerPage">
    <router-view v-slot="{ Component, route: page }">
      <!-- 每个缓存只属于一个打开的标签，关闭标签时释放对应的组件和监听器。 -->
      <KeepAlive v-for="item in retained" :key="item.path + ':' + item.version">
        <RoutePageBoundary v-if="page.path === item.path">
          <component :is="Component" />
        </RoutePageBoundary>
      </KeepAlive>
      <RoutePageBoundary v-if="!activeCached" :key="page.fullPath + ':' + store.viewKey">
        <component :is="Component" />
      </RoutePageBoundary>
    </router-view>
  </div>
</template>

<style scoped>
.routerPage{position:relative;padding:18px 22px;overflow:auto;box-sizing:border-box;flex:1;min-height:0;min-width:0}
@media(max-width:1000px){.routerPage{padding:14px}}
@media(max-width:720px){.routerPage{padding:10px}}
</style>
