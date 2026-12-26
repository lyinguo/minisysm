<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { ChartModel } from './dashboardPanel'

const props = defineProps<{ model: ChartModel }>()
const surface = ref<HTMLDivElement>()
const failed = ref(false)
const loading = ref(false)
let observer: ResizeObserver | undefined
let chart: ReturnType<typeof import('./chartRenderer').create> | undefined
let stopped = false

async function render() {
  if (loading.value) return
  failed.value = false
  loading.value = true
  try {
    // Wait for data before loading the chart engine. Never gate tasks or navigation on it.
    const renderer = await import('./chartRenderer')
    if (stopped || !surface.value) return
    if (!chart) {
      chart = renderer.create(surface.value)
      observer = new ResizeObserver(() => chart?.resize())
      observer.observe(surface.value)
    }
    chart.setOption(renderer.optionFor(props.model), { notMerge: true })
  } catch {
    if (!stopped) {
      chart?.clear()
      failed.value = true
    }
  } finally {
    loading.value = false
  }
}
onMounted(render)
watch(() => props.model, render)
onBeforeUnmount(() => {
  stopped = true
  observer?.disconnect()
  chart?.dispose()
  chart = undefined
})
</script>

<template>
  <div ref="surface" v-loading="loading" class="chart-surface" />
  <div v-if="failed" class="chart-failure" role="alert">
    图表显示失败
    <el-button link type="primary" @click="render">重试</el-button>
  </div>
</template>

<style scoped>
.chart-surface { width: 100%; height: 100%; }
.chart-failure { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: 8px; }
</style>
