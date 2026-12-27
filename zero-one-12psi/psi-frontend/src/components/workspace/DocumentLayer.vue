<script setup lang="ts">
import { provide, shallowReactive } from 'vue'
import { routerKey, routeLocationKey, routerViewLocationKey, viewDepthKey, RouterView,
  type Router, type RouteLocationNormalizedLoaded } from 'vue-router'
import { tabMemory } from '@/composables/useTabMemory'

// Only the embedded document owns its query and form memory. Neither leaks into another open tab.
const props = defineProps<{ scope: Router }>()
const current = props.scope.currentRoute
const location = {} as RouteLocationNormalizedLoaded
for (const key of Object.keys(current.value) as (keyof RouteLocationNormalizedLoaded)[]) {
  Object.defineProperty(location, key, { enumerable: true, get: () => current.value[key] })
}
provide(routerKey, props.scope)
provide(routeLocationKey, shallowReactive(location))
provide(routerViewLocationKey, current)
provide(viewDepthKey, 0)
provide(tabMemory, new Map())
</script>

<template>
  <RouterView v-slot="{ Component }">
    <slot :component="Component" />
  </RouterView>
</template>
