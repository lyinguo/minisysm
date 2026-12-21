<template>
  <section class="customer-export">
    <div class="scope">
      <span>导出范围</span>
      <el-radio-group v-model="scope" aria-label="导出范围">
        <el-radio-button value="selected">已勾选 {{ checked.length }} 家</el-radio-button>
        <el-radio-button value="page">当前页 {{ rows.length }} 家</el-radio-button>
      </el-radio-group>
    </div>

    <div v-if="loading" class="notice" role="status">正在加载客户和归属信息…</div>
    <div v-else-if="failed || !directory" class="notice" role="alert">
      {{ failed ? '客户列表加载失败' : '无法核实客户归属' }}，请重新加载后再导出。
      <el-button link type="primary" @click="$emit('retry')">重新加载</el-button>
    </div>
    <div v-else-if="!preview.length" class="notice">
      <strong>{{ rows.length ? '还没有勾选客户' : '当前列表没有客户' }}</strong>
      <span v-if="rows.length">可返回列表勾选客户，或选择“当前页”导出本页客户。</span>
      <span v-else>请返回列表调整查询条件。</span>
    </div>
    <template v-else>
      <div class="preview" tabindex="0" role="region" aria-label="客户导出预览">
        <table>
          <thead>
            <tr><th>客户名称 / 编号</th><th>所属组织</th><th>跟进人</th></tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in preview" :key="index">
              <td><strong>{{ row.name }}</strong><span>{{ row.code }}</span></td>
              <td>{{ row.department }}</td>
              <td :class="{ pending: row.pending }">{{ row.owner }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p>Excel 另含客户类别、客户等级和备注，共 7 列。{{ scope === 'page' ? '仅导出当前页，不含其他页。' : '' }}</p>
      <p v-if="pendingCount" class="pending">
        {{ pendingCount }} 家客户的归属待核实，Excel 会保留提示。可返回列表点击“去分配”。
      </p>
    </template>

    <footer>
      <el-button @click="$emit('close')">返回列表</el-button>
      <el-button
        type="primary"
        class="export-button-container"
        :icon="Download"
        :disabled="!preview.length"
        @click="download"
      >
        下载 Excel{{ preview.length ? '（' + preview.length + ' 家）' : '' }}
      </el-button>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { Download } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { exportCustomers, type CustomerExportRow } from '@/utils/customerWorkbook'
import { departmentLabel, ownerLabel, type Directory } from './ownership'

type CustomerRow = Pick<CustomerExportRow, 'name' | 'code' | 'category' | 'level'> & {
  id: string
  organization: string
  ownerUser: string
  remark?: string
}

const props = defineProps<{
  rows: CustomerRow[]
  selected: CustomerRow[]
  directory: Directory | null
  loading: boolean
  failed: boolean
}>()
defineEmits(['close', 'retry'])
const scope = ref<'selected' | 'page'>('selected')
const checked = computed(() => {
  const ids = new Set(props.selected.map(row => row.id))
  return props.rows.filter(row => ids.has(row.id))
})
const preview = computed(() => {
  const directory = props.directory
  if (!directory || props.failed || props.loading) return []
  const customers = scope.value === 'page' ? props.rows : checked.value
  return customers.map(row => ({
    code: row.code,
    name: row.name,
    category: row.category,
    level: row.level,
    department: departmentLabel(directory, row.organization),
    owner: ownerLabel(directory, row.organization, row.ownerUser),
    pending: !directory.matches(row.organization, row.ownerUser),
    remark: row.remark ?? ''
  }))
})

const pendingCount = computed(() => preview.value.filter(row => row.pending).length)

function download() {
  if (!preview.value.length) return
  try {
    exportCustomers(preview.value)
  } catch {
    ElMessage.error('生成客户 Excel 失败，请重试')
  }
}
</script>

<style scoped>
.customer-export {
  padding-top: 4px;
  color: var(--psi-ink);
}

.scope, footer {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.scope {
  margin-bottom: 18px;
  font-weight: 600;
}

.preview, .notice {
  border: 1px solid var(--psi-border);
  border-radius: 10px;
}

.notice {
  display: grid;
  gap: 8px;
  padding: 28px 16px;
  text-align: center;
  background: var(--psi-canvas);
}

.preview {
  max-height: min(260px, 34vh);
  overflow: auto;
}

table {
  width: 100%;
  table-layout: fixed;
  text-align: left;
  border-spacing: 0;
  font-size: 13px;
}

th, td {
  padding: 10px 14px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

th {
  position: sticky;
  top: 0;
  background: var(--psi-canvas);
}

th:first-child {
  width: 38%;
}

td {
  border-top: 1px solid var(--psi-border);
}

td span {
  display: block;
  font-variant-numeric: tabular-nums;
}

td span, p, .notice span {
  color: var(--psi-muted);
  font-size: 13px;
}

p {
  margin: 10px 0 0;
  line-height: 1.6;
}

.pending {
  color: #935310;
}

footer {
  justify-content: flex-end;
  margin-top: 22px;
}

footer .el-button + .el-button {
  margin: 0;
}

@media (max-width: 540px) {
  th, td {
    padding: 8px 5px;
    font-size: 12px;
  }
  .scope {
    gap: 8px;
  }
  footer {
    gap: 6px;
  }
}
</style>
