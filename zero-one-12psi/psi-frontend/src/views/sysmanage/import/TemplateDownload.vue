<template>
  <el-button type="primary" :link="compact" :icon="Download" :loading="busy" :disabled="!id" @click="download">
    {{ failed ? '重试下载' : '下载原文件' }}
  </el-button>
  <div v-if="failed" class="download-tip" role="alert">
    {{ failed }} 如需批量导入资料，可直接下载
    <el-button type="primary" link @click="emit('examples')">业务模板（含示例）</el-button>。
    如需原文件，请联系管理员核对后重新上传。
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { Download } from '@element-plus/icons-vue'
import { downloadTemplateFile } from '@/apis/sysmanage/import'

const props = defineProps<{ id?: string; name?: string; compact?: boolean }>()
const emit = defineEmits<{ examples: [] }>()
const busy = ref(false)
const failed = ref('')
watch(() => props.id, () => { failed.value = '' })

async function download() {
  const id = props.id
  if (!id || busy.value) return
  busy.value = true
  failed.value = ''
  try {
    await downloadTemplateFile(id, props.name || 'template')
  } catch (error) {
    if (props.id !== id) return
    const message = error instanceof Error ? error.message : ''
    failed.value = /FastDFS|历史|文件不存在|存储/.test(message)
      ? '旧文件暂时无法读取，只影响这份原文件的下载。'
      : '原文件下载失败，请检查网络或下载权限后重试。'
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.download-tip { width: 100%; box-sizing: border-box; margin-top: 10px; background: #fff7e8; color: #88500b; border-radius: 6px; padding: 10px; font-size: 13px; line-height: 1.7; }
</style>
