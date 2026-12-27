<script setup lang="ts">
import { onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useHttp } from '@/plugins/http'
import { endpoint, label, type Operation, type Choice } from './cashDraft'

type Status = {
  number: string; total: number; canDelete: boolean; canReview: boolean; approved: boolean; revision?: string; reason?: string
  changes?: (Choice & { delta: number })[]
}
const props = defineProps<{ id: string; kind: Operation }>()
const emit = defineEmits<{ changed: []; discarded: [] }>()
const http = useHttp()
const info = shallowRef<Status>()
const error = ref('')
const busy = ref(false)
defineExpose({ busy })
let request = 0
onBeforeUnmount(() => {
  request++
  info.value = undefined
})
async function load() {
  const seq = ++request
  info.value = undefined
  busy.value = true
  error.value = ''
  try {
    const response = await http.get<Status>(endpoint(props.kind) + '/cash-state', { id: props.id })
    if (seq !== request) return
    if (response.code !== 10000 || !response.data?.number)
      throw new Error(response.message || '暂时无法核对资金状态')
    info.value = response.data
  } catch (e) {
    if (seq === request) error.value = e instanceof Error ? e.message : '资金状态加载失败'
  } finally { if (seq === request) busy.value = false }
}
async function discard() {
  const original = info.value
  if (!original?.revision || !original.canDelete || original.approved || busy.value) return
  try {
    await ElMessageBox.confirm('删除草稿 ' + original.number + '？未审核的草稿没有资金流水。', '删除草稿',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' })
  } catch { return }
  if (original !== info.value || busy.value) return
  const seq = ++request
  busy.value = true
  try {
    const params = new URLSearchParams({ id: props.id, revision: original.revision })
    const r = await http.post(endpoint(props.kind) + '/cash-discard?' + params, {})
    if (seq !== request) return
    if (r.code !== 10000) throw new Error(r.message || '请刷新后重新核对')
    ElMessage.success('草稿已删除')
    emit('discarded')
  } catch (e) {
    if (seq === request) {
      ElMessage.error(e instanceof Error ? e.message : '请重新查单')
      await load()
    }
  } finally { if (seq === request) busy.value = false }
}
async function toggle() {
  const original = info.value
  if (!original?.revision || busy.value) return
  const approve = !original.approved
  const action = approve ? '审核入账' : '反审核'
  const changes = (original.changes || []).map(c => {
    const delta = approve ? c.delta : -c.delta
    return label(c) + (delta > 0 ? ' 增加 ' : ' 减少 ') + Math.abs(delta) + ' 元'
  }).join('，')
  try {
    await ElMessageBox.confirm(original.number + '，' + changes + '。确认继续？', action,
      { confirmButtonText: '确认' + action, cancelButtonText: '取消', type: 'warning' })
  } catch { return }
  if (original !== info.value || busy.value) return
  busy.value = true
  const seq = ++request
  try {
    const params = new URLSearchParams({ id: props.id, approve: String(approve), revision: original.revision })
    const r = await http.post(endpoint(props.kind) + '/cash-review?' + params, {})
    if (seq !== request) return
    if (r.code !== 10000) throw new Error(r.message || '请刷新后重新核对')
    ElMessage.success(approve ? '已入账' : '已撤销入账，余额已按原单恢复')
    emit('changed')
  } catch (e) {
    if (seq === request) ElMessage.error(e instanceof Error ? e.message : '请查单核对实际结果')
  } finally {
    if (seq === request) await load()
  }
}
watch(() => [props.kind, props.id], load, { immediate: true })
</script>

<template>
  <section class="cash-review" aria-live="polite">
    <div v-if="error || info?.reason" role="alert">{{ error || info?.reason }}</div>
    <template v-else-if="info">
      <strong>{{ info.number }} · {{ info.approved ? '已入账' : '已保存，待审核' }}</strong>
      <div v-for="(change, i) in info.changes" :key="i">
        {{ label(change) }} · {{ info.approved ? '已' : '审核后将' }}{{ change.delta > 0 ? '增加' : '减少' }}
        {{ Math.abs(change.delta) }} 元
      </div>
      <el-button v-if="info.canReview" type="primary" :disabled="busy || !info.revision" @click="toggle">
        {{ info.approved ? '反审核' : '审核入账' }}
      </el-button>
      <el-button v-if="!info.approved && info.canDelete" :disabled="busy" @click="discard">删除草稿</el-button>
    </template>
    <el-button link :loading="busy" @click="load">刷新入账状态</el-button>
  </section>
</template>

<style scoped>
.cash-review { margin: 12px 0; padding: 14px; background: var(--el-color-primary-light-9); border-radius: 10px; line-height: 1.8; overflow-wrap: anywhere; }
.cash-review .el-button { margin-top: 10px; }
[role=alert] { color: var(--el-color-danger-dark-2); }
</style>
