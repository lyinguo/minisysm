<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const failed = ref(false)
const stop = router.onError((_error, _to, from) => {
  if (!from.matched.length) failed.value = true
})
onUnmounted(stop)
function retry() {
  window.location.reload()
}
</script>

<template>
  <router-view v-slot="{ Component }">
    <component v-if="Component" :is="Component" />
    <el-result v-else-if="failed" icon="error" title="页面加载失败" sub-title="请检查网络或服务状态后重试。">
      <template #extra><el-button type="primary" @click="retry">重新加载</el-button></template>
    </el-result>
    <div v-else class="startup-status" role="status">正在加载页面…</div>
  </router-view>
</template>

<style scoped>
.startup-status { display:grid; place-items:center; min-height:100vh; color:#526176; background:#f3f6fb }
</style>
