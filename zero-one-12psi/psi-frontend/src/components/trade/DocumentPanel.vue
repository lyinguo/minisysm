<script setup lang="ts">
import { inject, onMounted, ref } from 'vue'
import { matchedRouteKey, onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import { ArrowLeft } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'

const props = defineProps<{
  title: string
  back: string
  busy?: boolean
  dirty?: boolean
  managed?: boolean
  allowUpdate?: boolean
  hideClose?: boolean
}>()
const emit = defineEmits<{ close: [] }>()
const heading = ref<HTMLElement>()
const confirming = ref(false)

async function canLeave() {
  if (props.busy) {
    ElMessage.warning('正在处理单据，请稍后再离开')
    return false
  }
  if (props.managed || !props.dirty) return true
  if (confirming.value) return false
  confirming.value = true
  try {
    await ElMessageBox.confirm('离开后，未保存的修改将丢失。', '单据有未保存的修改', {
      type: 'warning', confirmButtonText: '放弃修改', cancelButtonText: '继续编辑'
    })
    return !props.busy
  } catch {
    return false
  } finally {
    confirming.value = false
  }
}
async function close() {
  if (await canLeave()) emit('close')
}

// Menu and tab navigation stay available while the document is open.
if (inject(matchedRouteKey, undefined) && !props.managed) {
  onBeforeRouteLeave(canLeave)
  if (!props.allowUpdate) onBeforeRouteUpdate(canLeave)
}
onMounted(() => {
  heading.value?.focus({ preventScroll: true })
  const viewport = heading.value?.closest('.routerPage')
  if (viewport) viewport.scrollTop = 0
})
</script>

<template>
  <section class="document-panel" :aria-label="title">
    <header class="detail-heading">
      <el-button :icon="ArrowLeft" :disabled="busy" @click="close">{{ back }}</el-button>
      <h2 ref="heading" tabindex="-1">{{ title }}</h2>
    </header>
    <slot />
    <footer v-if="!hideClose || $slots.actions" class="detail-actions">
      <slot name="actions" />
      <el-button v-if="!hideClose" :disabled="busy" @click="close">关闭</el-button>
    </footer>
  </section>
</template>

<style scoped>
.document-panel {
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
  padding: 0 clamp(12px, 1.5vw, 22px);
  border: 1px solid var(--psi-border);
  border-radius: 12px;
  background: var(--el-bg-color);
}
.detail-heading, .detail-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 14px 0;
}
.detail-heading { border-bottom: 1px solid var(--psi-border); margin-bottom: 12px; }
.detail-heading h2 { margin: 0; font-size: 17px; color: var(--el-text-color-primary); outline: none; }
.detail-actions { justify-content: flex-end; border-top: 1px solid var(--psi-border); }
.detail-actions :deep(.el-button) { margin: 0; }
</style>
