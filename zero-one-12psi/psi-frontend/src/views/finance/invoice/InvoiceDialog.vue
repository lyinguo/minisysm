<template>
  <DocumentPanel v-if="visible" class="invoice-editor" title="登记购销发票"
    back="返回待开票单据" :busy="loading" :dirty="dirty" @close="handleClose">
    <el-form :disabled="loading" :model="form" label-width="100px" ref="formRef" :rules="rules">
      <el-form-item label="发票号码">
        <div class="auto-number">
          <strong>保存成功后自动生成</strong>
          <span>系统登记号按日递增，生成后不可修改。外部票号可记在备注里。</span>
        </div>
      </el-form-item>
      <el-form-item label="本次开票金额">
        <div class="amounts">
          <div v-for="item in lines" :key="item.id" class="line">
            <span>{{ item.orderNo }}<small>可开 ¥{{ item.limit }}</small></span>
            <el-input-number v-model="item.amount" :controls="false" :precision="4" :min="0"
              :max="item.limit" :aria-label="'本次开票金额 ' + item.orderNo" />
          </div>
          <b>合计 ¥{{ totalAmount }}</b>
        </div>
      </el-form-item>
      <el-form-item label="开票时间" prop="invoiceDate">
        <el-date-picker
          v-model="form.invoiceDate"
          type="date"
          placeholder="选择开票时间"
          value-format="YYYY-MM-DD"
          style="width: 100%"
        />
      </el-form-item>
      <el-form-item label="发票抬头" prop="invoiceTitle">
        <el-input v-model="form.invoiceTitle" placeholder="请输入票面上的购买方名称" maxlength="64" />
      </el-form-item>
      <el-form-item label="发票附件" prop="attachment">
        <el-upload
          action="#"
          :auto-upload="false"
          :on-change="handleFileChange"
          :on-remove="handleFileRemove"
          :file-list="fileList"
        >
          <el-button type="primary">点击上传</el-button>
        </el-upload>
      </el-form-item>
      <el-form-item label="备注信息" prop="remark">
        <el-input v-model="form.remark" type="textarea" :rows="3" placeholder="可填写外部票号或其他备注" maxlength="256" />
      </el-form-item>
    </el-form>
    <template #actions>
      <el-button type="primary" @click="handleConfirm" :loading="loading">确认登记</el-button>
    </template>
  </DocumentPanel>
</template>

<script setup lang="ts">
import { ref, reactive, watch, computed } from 'vue'
import { ElMessage } from 'element-plus'
import type { UploadFile } from 'element-plus'
import DocumentPanel from '@/components/trade/DocumentPanel.vue'
import { TradeInvoiceAPI } from '@/apis/finance/otherDocuments'

interface InvoiceForm {
  invoiceDate: string
  invoiceTitle: string
  attachment?: File
  remark: string
}

interface Props {
  visible: boolean
  selectedRecords: Array<{
    id: string; typeCode: string; orderNo: string; contactUnit: string; invoiceAmount: number
  }>
}

const props = defineProps<Props>()
const emit = defineEmits(['update:visible', 'invoice-success'])

const lines = ref<Array<{
  id: string; type: string; orderNo: string; amount: number | undefined; limit: number
}>>([])
const totalAmount = computed(() => (lines.value.reduce((n, row) =>
  n + Math.round((row.amount || 0) * 10000), 0) / 10000).toLocaleString('zh-CN', {
  minimumFractionDigits: 2, maximumFractionDigits: 4
}))
const formRef = ref()
const loading = ref(false)
const fileList = ref<UploadFile[]>([])

const form = reactive<InvoiceForm>({
  invoiceDate: '',
  invoiceTitle: '',
  remark: ''
})

const rules = {
  invoiceDate: [{ required: true, message: '请选择开票时间', trigger: 'change' }],
  invoiceTitle: [{ required: true, message: '请输入发票抬头', trigger: 'blur' }]
}

const clean = ref('')
const snapshot = () => JSON.stringify([form.invoiceDate, form.invoiceTitle, form.remark,
  form.attachment?.name, lines.value.map(line => line.amount)])
const dirty = computed(() => clean.value !== snapshot())

watch(
  () => props.visible,
  (val) => {
    if (val) {
      lines.value = props.selectedRecords.map(record => ({
        id: record.id, type: record.typeCode, orderNo: record.orderNo,
        amount: record.invoiceAmount, limit: record.invoiceAmount
      }))
      form.invoiceDate = new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Shanghai' })
      form.attachment = undefined
      const first = props.selectedRecords[0]
      form.invoiceTitle = first && ['sell', 'sre'].includes(first.typeCode) ? first.contactUnit : ''
      form.remark = ''
      fileList.value = []
      clean.value = snapshot()
    }
  },
  { immediate: true }
)

const handleFileChange = (file: UploadFile) => {
  form.attachment = file.raw
}

const handleFileRemove = (_file: UploadFile, files: UploadFile[]) => {
  form.attachment = files[files.length - 1]?.raw
}

const handleClose = () => {
  emit('update:visible', false)
}

const handleConfirm = async () => {
  if (!formRef.value || loading.value) return
  loading.value = true

  try {
    const valid = await formRef.value.validate()
    if (!valid) return

    if (!lines.value.length || lines.value.some(item => !item.type || !item.id ||
      !item.amount || item.amount < 0.01 || item.amount > item.limit)) {
      ElMessage.error('请逐单填写本次开票金额，金额不能超过可开余额')
      return
    }
    const infos = lines.value.map(({ type, id, amount }) => ({ type, id, amount }))
    const body = {
      infos,
      time: `${form.invoiceDate} 00:00:00`,
      title: form.invoiceTitle,
      file: form.attachment ? form.attachment.name : '',
      data: form.remark
    }

    const res = await TradeInvoiceAPI.add(body)
    if (res?.code !== 10000) {
      throw new Error(res?.message || '开票失败')
    }

    emit('invoice-success', res.data)
    handleClose()
  } catch (error: unknown) {
    ElMessage.error(error instanceof Error ? error.message : '开票失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.invoice-editor .el-form { max-width: 760px; margin: 20px auto; }
.auto-number, .amounts { display: grid; width: 100%; gap: 6px; line-height: 1.6; }
.auto-number { padding: 10px 14px; border-radius: 8px; color: #09675e; background: #ecf8f5; }
.auto-number span, small { display: block; color: #52677d; font-size: 13px; }
.line { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; overflow-wrap: anywhere; }
.amounts b { text-align: right; }
</style>
