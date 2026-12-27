<template>
  <el-button :type="submitted ? 'default' : 'primary'" :loading="busy" :disabled="waiting || disabled" @click="change">
    {{ waiting ? '请稍候' : submitted ? '撤回提交' : '提交审批' }}
  </el-button>
</template>

<script setup lang="ts">
import { useReviewThrottle } from '@/components/trade/useReviewThrottle'
import { ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'

const props = defineProps<{
  id: string
  number: string
  supplier: string
  version?: string
  submitted: boolean
  disabled?: boolean
}>()
const emit = defineEmits<{ busy: [value: boolean]; changed: [result: { submitted: boolean; version: string }] }>()
const { notice, waiting, rejected, reset: clearThrottle } = useReviewThrottle()
const busy = ref(false)
watch(() => [props.id, props.version, props.submitted], clearThrottle)
async function change() {
  if (props.disabled || busy.value || waiting.value) return
  clearThrottle()
  const { id, number, supplier, version, submitted } = props
  if (!id || !version) return ElMessage.warning('请刷新采购订单列表后重试')
  busy.value = true
  emit('busy', true)
  try {
    const action = submitted ? '撤回提交' : '提交审批'
    const hint = submitted ? '撤回后可修改并重新提交。' : '提交后进入待审核列表，审核前可撤回。'
    await ElMessageBox.confirm(`${supplier} · ${number}，确认${action}？${hint}`, action, {
      confirmButtonText: action,
      cancelButtonText: '取消'
    })
    const result = await PurchaseOrderAPI.submission(id, version, !submitted)
    if (result.code !== 10000 || !result.data)
      throw new Error(result.message || '操作失败，请刷新后重试')
    emit('changed', result.data)
    ElMessage.success(submitted ? '已撤回，订单恢复为草稿' : '已提交，等待审核')
  } catch (error) {
    if (id === props.id && version === props.version && rejected(error, submitted ? '撤回提交' : '提交审批')) {
      ElMessage.warning(notice.value)
      return
    }
    if (error !== 'cancel' && error !== 'close')
      ElMessage.error(error instanceof Error ? error.message : '操作失败，请检查订单状态和操作权限')
  } finally {
    busy.value = false
    emit('busy', false)
  }
}
</script>
