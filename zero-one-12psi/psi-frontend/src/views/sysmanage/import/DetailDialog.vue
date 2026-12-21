<!-- src/views/sysmanage/import/DetailDialog.vue -->
<template>
  <el-dialog v-model="visible" title="模板详情" width="min(500px, 94vw)">
    <el-descriptions :column="1" border>
      <el-descriptions-item label="模板名称">
        {{ currentFormData.templateName || '' }}
      </el-descriptions-item>

      <el-descriptions-item label="使用位置">
        {{ usage.location }}
      </el-descriptions-item>
      <el-descriptions-item label="存储方式">
        {{ currentFormData.saveType === 'local' ? '本地存储' : currentFormData.saveType?.includes('/') ? '历史记录' : currentFormData.saveType }}
      </el-descriptions-item>

      <el-descriptions-item label="业务影响">
        <el-tag :type="usage.active ? 'success' : 'info'">{{ usage.label }}</el-tag>
        {{ usage.effect }}
      </el-descriptions-item>
      <el-descriptions-item v-if="business" label="导入成功后">
        {{ business.effect }}
      </el-descriptions-item>

      <el-descriptions-item label="备注">
        {{ currentFormData.remark && currentFormData.remark !== 'null' ? currentFormData.remark : '未填写' }}
      </el-descriptions-item>
    </el-descriptions>

    <!-- 文件预览区域 -->
    <div class="file-preview" v-if="currentFormData.savePath || currentFormData.downloadUrl">
      <div class="preview-title">文件操作</div>
      <TemplateDownload v-if="visible" :id="currentFormData.id" :name="currentFormData.templateName" @examples="emit('examples')" />
    </div>

    <template #footer>
      <div class="dialog-footer">
        <el-button @click="handleClose">关闭</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script lang="ts" setup>
import { ref, computed, watch } from 'vue'
import { linkedBusiness, templateUsage } from './businessTemplates'
import TemplateDownload from './TemplateDownload.vue'
import type { ImportTemplateList } from '@/apis/sysmanage/import/type'


const props = defineProps<{
  visible: boolean
  formData?: ImportTemplateList
}>()

const emit = defineEmits<{
  (e: 'update:visible', value: boolean): void
  (e: 'close'): void
  (e: 'examples'): void
}>()

const visible = ref(props.visible)

// 使用 computed 属性来确保数据实时更新
const currentFormData = computed<ImportTemplateList>(() => {
  return {
    templateName: '',
    saveType: '',
    status: 0,
    remark: '',
    ...props.formData
  }
})

const usage = computed(() => templateUsage(currentFormData.value))
const business = computed(() => linkedBusiness(currentFormData.value.templateCode))

// 监听 visible 变化
watch(
  () => props.visible,
  (val) => {
    visible.value = val
  }
)

// 同步 visible 变化到父组件
watch(visible, (val) => {
  emit('update:visible', val)
})

const handleClose = () => {
  visible.value = false
  emit('close')
}
</script>

<style scoped>
.dialog-footer {
  display: flex;
  justify-content: flex-end;
}

.file-preview {
  margin-top: 20px;
  padding: 16px;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  background-color: #fafafa;
}

.preview-title {
  font-weight: bold;
  margin-bottom: 12px;
  color: #606266;
}

.preview-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.file-info {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.file-name {
  font-size: 14px;
  color: #909399;
  word-break: break-all;
}

:deep(.el-descriptions) {
  margin-bottom: 0;
}

:deep(.el-descriptions__label) {
  width: 100px;
  font-weight: normal;
}

:deep(.el-descriptions__content) {
  color: #606266;
}
</style>
