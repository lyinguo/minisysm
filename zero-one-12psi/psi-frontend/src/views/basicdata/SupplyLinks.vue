<template>
  <el-dialog
    :model-value="true"
    :title="pick ? '选择供货商' : reverse ? '供应商品' : '商品供货商'"
    width="min(740px,94vw)"
    append-to-body
    :close-on-click-modal="false"
    :show-close="!busy"
    :close-on-press-escape="!busy"
    @close="emit('close')"
  >
    <div class="identity">
      <strong>{{ subject.name }}</strong> {{ subject.number || '' }}
    </div>
    <p>
      {{
        reverse ? '选择这家供应商可以供应的商品。' : '只列出本组织和公共供应商。'
      }}关联后，采购订单就能选用。停用不会删除历史单据。
    </p>
    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />
    <div class="links-filters">
      <el-input
        v-model="keyword"
        :placeholder="reverse ? '按商品名称或编号搜索' : '按供应商名称或编号搜索'"
        clearable
      />
      <el-radio-group v-model="filter">
        <el-radio-button value="all">全部</el-radio-button>
        <el-radio-button value="linked">已关联 {{ activeCount }}</el-radio-button>
        <el-radio-button value="free">未关联</el-radio-button>
        <el-radio-button value="disabled">已停用</el-radio-button>
      </el-radio-group>
    </div>
    <el-table
      v-loading="loading"
      :data="pageRows"
      max-height="380"
      row-key="id"
      :empty-text="error ? '请先处理上方提示' : '没有匹配的资料，试试清空搜索条件或检查所属组织'"
    >
      <el-table-column prop="name" :label="reverse ? '商品' : '供应商'" min-width="165">
        <template #default="{ row }"
          >{{ row.name }} <small v-if="row.spec">{{ row.spec }}</small></template
        >
      </el-table-column>
      <el-table-column prop="number" label="编号" min-width="118" />
      <el-table-column label="供货关系" width="95">
        <template #default="{ row }">
          <el-tag :type="row.enabled ? 'success' : 'info'">{{
            row.enabled == null ? '未关联' : row.enabled ? '已关联' : '已停用'
          }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="148" align="center" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="pick || !row.enabled"
            type="primary"
            link
            :disabled="busy"
            @click="row.enabled ? emit('select', row.id) : change(row, true)"
          >
            {{
              row.enabled
                ? '选用'
                : (row.enabled == null ? '关联' : '启用') + (pick ? '并选用' : '')
            }}
          </el-button>
          <el-button
            v-if="row.enabled"
            link
            type="danger"
            :disabled="busy"
            @click="change(row, false)"
            >停用</el-button
          >
        </template>
      </el-table-column>
    </el-table>
    <el-pagination
      v-if="filtered.length > size"
      v-model:current-page="page"
      :page-size="size"
      :total="filtered.length"
      layout="total, prev, pager, next"
      small
    />
    <template #footer>
      <el-button v-if="error" :disabled="busy" @click="load">重试</el-button>
      <el-button v-if="pick" :disabled="busy" @click="emit('manage')">供应商资料</el-button>
      <el-button :disabled="busy" @click="emit('close')">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { PurchaseOrderAPI } from '@/apis/purchase/PurchaseBooking/order'

type Link = { id: string; name: string; number?: string; spec?: string; enabled?: number | null }
const props = defineProps<{ subject: Link; reverse?: boolean; pick?: boolean }>()
const emit = defineEmits<{ close: []; select: [id: string]; changed: []; manage: [] }>()
const rows = ref<Link[]>([])
const error = ref('')
const loading = ref(false)
const busy = ref(false)
const filter = ref('all')
const keyword = ref('')
const page = ref(1)
const size = 10
const activeCount = computed(() => rows.value.filter((row) => row.enabled).length)
const filtered = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  return rows.value.filter((row) => {
    const state = row.enabled == null ? 'free' : row.enabled ? 'linked' : 'disabled'
    return (
      (filter.value === 'all' || state === filter.value) &&
      (!query ||
        [row.name, row.number, row.spec].some((field) => field?.toLowerCase().includes(query)))
    )
  })
})
const pageRows = computed(() => filtered.value.slice((page.value - 1) * size, page.value * size))
watch([filter, keyword], () => {
  page.value = 1
})
async function load() {
  loading.value = true
  error.value = ''
  try {
    const result = props.reverse
      ? await PurchaseOrderAPI.supplyProducts(props.subject.id)
      : await PurchaseOrderAPI.supplyOptions(props.subject.id)
    if (result.code === 403) throw new Error('当前账号没有维护供货关系的权限，请联系管理员。')
    if (result.code !== 10000 || !Array.isArray(result.data))
      throw new Error(result.message || '供货关系加载失败')
    rows.value = result.data
  } catch (e) {
    error.value = e instanceof Error ? e.message : '供货关系加载失败，请检查权限'
  } finally {
    loading.value = false
  }
}
async function change(row: Link, enabled: boolean) {
  if (busy.value) return
  const [goods, supplier] = props.reverse ? [row, props.subject] : [props.subject, row]
  busy.value = true
  try {
    if (!enabled)
      await ElMessageBox.confirm(
        `停用「${supplier.name}」对「${goods.name}」的供货关系？使用此关系的未审核订单将无法审核。`,
        '停用供货关系',
        { type: 'warning' }
      )
    error.value = ''
    const result = await PurchaseOrderAPI.setSupply(goods.id, supplier.id, enabled)
    if (result.code !== 10000) throw new Error(result.message || '供货关系保存失败')
    row.enabled = enabled ? 1 : 0
    if (enabled && props.pick) emit('select', row.id)
    else {
      emit('changed')
      ElMessage.success(enabled ? '已关联，可在采购订单选用' : '供货关系已停用')
    }
  } catch (e) {
    if (e !== 'cancel' && e !== 'close')
      error.value = e instanceof Error ? e.message : '供货关系保存失败'
  } finally {
    busy.value = false
  }
}
onMounted(load)
</script>
<style scoped>
.identity {
  font-size: 14px;
  color: var(--el-text-color-secondary);
  overflow-wrap: anywhere;
}
.identity strong {
  font-size: 17px;
  color: var(--el-text-color-primary);
  margin-right: 10px;
}
p {
  line-height: 1.6;
}
.links-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin: 16px 0;
}
.links-filters .el-input {
  flex: 1;
  min-width: 220px;
}
.el-pagination {
  margin-top: 12px;
  justify-content: flex-end;
}
small {
  color: var(--el-text-color-secondary);
}
</style>
