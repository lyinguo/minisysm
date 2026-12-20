<template>
  <section class="number-center" aria-label="单据编号管理">
    <div class="number-panel selection">
      <div class="type-control">
        <label for="number-type">单据类型</label>
        <el-select
          id="number-type" v-model="selectedType" filterable
          placeholder="输入名称或前缀查找" :disabled="writing"
          @change="selectType"
        >
          <el-option-group v-for="group in documentTypes" :key="group.label" :label="group.label">
            <el-option
              v-for="item in group.children" :key="item.value"
              :label="item.label + ' · ' + item.value" :value="item.value"
            />
          </el-option-group>
        </el-select>
        <el-button
          class="generate" type="primary" :icon="Plus"
          :loading="generating" :disabled="loading || !!deleting || !!loadError"
          @click="generate"
        >生成编号</el-button>
      </div>
      <div class="example">
        <span>编号示例</span>
        <div class="parts">
          <div><b>{{ selectedType }}</b>类型前缀</div>
          <span>+</span>
          <div><b>{{ exampleDate }}</b>生成日期</div>
          <span>+</span>
          <div><b>1</b>流水号</div>
        </div>
      </div>
    </div>

    <div v-if="issued" class="issued" role="status">
      <el-icon><CircleCheckFilled /></el-icon>
      <span>已生成{{ selectedName }}编号</span>
      <strong class="code">{{ issued.code }}</strong>
      <el-button link type="primary" :icon="CopyDocument" @click="copy(issued.code)">复制编号</el-button>
    </div>

    <div class="number-panel history">
      <div class="history-toolbar">
        <h2>{{ selectedName }}编号记录</h2>
        <span v-if="!loadError && !loading" class="count">共 {{ matches.length }} 条</span>
        <div class="search-tools" role="search" aria-label="查询编号记录">
          <el-input v-model="keyword" placeholder="搜索编号或流水号" aria-label="搜索编号或流水号"
            clearable :prefix-icon="Search" @input="page = 1" />
          <el-button :icon="Refresh" :disabled="writing || loading" @click="reload">刷新</el-button>
        </div>
      </div>

      <el-alert v-if="loadError" type="error" :closable="false" :title="loadError" show-icon>
        <el-button link type="primary" @click="reload">重新加载</el-button>
      </el-alert>
      <el-table v-else :data="visibleRows" v-loading="loading" class="number-list" :key="selectedType">
        <el-table-column label="完整编号" min-width="206">
          <template #default="{ row }">
            <span v-if="row.code" class="code">{{ row.code }}</span>
            <span v-else class="invalid">编号信息不完整</span>
          </template>
        </el-table-column>
        <el-table-column prop="serial" label="流水号" min-width="86" />
        <el-table-column label="生成日期" min-width="116">
          <template #default="{ row }">{{ row.date || '日期缺失或异常' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="138" align="center">
          <template #default="{ row }">
            <el-button link type="primary" :disabled="!row.code" @click="copy(row.code)">复制</el-button>
            <el-button link type="danger" :loading="deleting === row.code && !!row.code"
              :disabled="writing || !row.code || loading" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty>
          <div v-if="!loading" class="empty">
            <el-icon :size="27"><Document /></el-icon>
            <strong>{{ keyword.trim() ? '没有匹配的编号' : '暂无' + selectedName + '编号' }}</strong>
            <el-button v-if="keyword.trim()" link type="primary" @click="clearSearch">清空搜索</el-button>
            <span v-else>需要新编号时，点击上方“生成编号”。</span>
          </div>
        </template>
      </el-table>
      <el-pagination v-if="!loadError && matches.length > 10"
        :current-page="page" :page-size="pageSize" :total="matches.length"
        :page-sizes="[10, 20, 50]" layout="sizes, prev, pager, next, jumper"
        @update:current-page="page = $event" @update:page-size="changeSize" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import dayjs from 'dayjs'
import { CircleCheckFilled, CopyDocument, Document, Plus, Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { addReceiptNumber, queryAllDocument, removeReceiptNumber } from '@/apis/advancedSettings/numbertype'
import { documentTypes, filterNumbers, isInitialRow, toRecord, type NumberRecord } from './numbering'

const selectedType = ref('CGDD')
const options = documentTypes.flatMap(group => group.children)
const selectedName = computed(() => options.find(item => item.value === selectedType.value)?.label)
const exampleDate = dayjs().format('YYYYMMDD')
const rows = ref<NumberRecord[]>([])
const issued = ref<NumberRecord>()
const keyword = ref('')
const page = ref(1)
const pageSize = ref(10)
const matches = computed(() => filterNumbers(rows.value, keyword.value))
const visibleRows = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return matches.value.slice(start, start + pageSize.value)
})
const loading = ref(false)
const loadError = ref('')
const generating = ref(false)
const deleting = ref('')
const writing = computed(() => generating.value || !!deleting.value)
let lastRequest = 0

function clearSearch() {
  keyword.value = ''
  page.value = 1
}

function changeSize(size: number) {
  pageSize.value = size
  page.value = 1
}

function selectType() {
  issued.value = undefined
  rows.value = []
  clearSearch()
  reload()
}

// 编号服务按类型返回全部记录，搜索和分页都在这一组记录中完成。
async function reload() {
  const request = ++lastRequest
  const type = selectedType.value
  loadError.value = ''
  loading.value = true
  try {
    const result = await queryAllDocument({ NumberType: type, pageIndex: 1, pageSize: 100 })
    if (request !== lastRequest) return
    if (result.code !== 10000 || !result.data) throw new Error()
    const records = result.data.rows ?? []
    if (records.length < result.data.total) throw new Error('编号列表不完整')
    rows.value = records.filter(item => !isInitialRow(item)).map(item => toRecord(item, type))
    page.value = Math.min(page.value, Math.max(1, Math.ceil(matches.value.length / pageSize.value)))
    if (issued.value && !rows.value.some(row => row.code === issued.value?.code)) issued.value = undefined
    return true
  } catch {
    if (request === lastRequest) {
      rows.value = []
      loadError.value = '无法加载' + selectedName.value + '的完整编号记录，请刷新后重试。'
    }
    return false
  } finally {
    if (request === lastRequest) loading.value = false
  }
}

async function generate() {
  if (writing.value || loading.value || loadError.value) return
  generating.value = true
  issued.value = undefined
  const type = selectedType.value
  try {
    const result = await addReceiptNumber({ NumberType: type })
    if (result.code !== 10000 || !result.data) throw new Error()
    const created = toRecord(result.data, type)
    clearSearch()
    if (await reload()) {
      const confirmed = rows.value.find(row => row.serial === created.serial && row.rawDate === created.rawDate)
      if (!confirmed?.code) throw new Error()
      issued.value = confirmed
    } else {
      ElMessage.warning('已提交生成请求，请刷新核对记录后再操作。')
    }
  } catch {
    ElMessage.error('未能确认生成结果，请先刷新列表核对，避免重复生成。')
  } finally {
    generating.value = false
  }
}

async function remove(row: NumberRecord) {
  if (writing.value || !row.code || row.type !== selectedType.value) return
  deleting.value = row.code
  try {
    await ElMessageBox.confirm(
      '确定删除编号 ' + row.code + ' 吗？删除后，后续生成时可能再次使用该流水号。',
      '删除编号记录',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
    )
    const result = await removeReceiptNumber({
      numberType: row.type, create_time: row.rawDate, number: row.serial
    })
    if (result.code !== 10000 || result.data !== 'success') throw new Error()
    if (issued.value?.code === row.code) issued.value = undefined
    if (await reload()) {
      if (rows.value.some(entry => entry.code === row.code)) throw new Error()
      ElMessage.success('已删除编号记录')
    }
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error('未能确认删除结果，请刷新编号记录。')
  } finally {
    deleting.value = ''
  }
}

async function copy(code: string) {
  try {
    await navigator.clipboard.writeText(code)
    ElMessage.success('编号已复制')
  } catch {
    ElMessage.warning('浏览器无法自动复制，请选中完整编号后手动复制。')
  }
}

onMounted(reload)
</script>

<style scoped>
.number-center {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  container-type: inline-size;
  color: #26344a;
  font-size: 14px;
}
.number-panel {
  padding: 20px 24px;
  background: #fff;
  border: 1px solid var(--psi-border);
  border-radius: 12px;
  min-width: 0;
}
.selection, .type-control, .example, .parts, .history-toolbar, .search-tools, .issued {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}
.selection { justify-content: space-between; gap: 20px; }
.type-control label { font-weight: 600; }
.type-control .el-select { width: 236px; }
.example {
  color: #586c86;
  font-size: 13px;
  background: #f4f7fe;
  border-radius: 8px;
  padding: 12px 18px;
  gap: 24px;
}
.parts { color: #61738d; font-size: 12px; gap: 16px; }
.parts div { display: grid; gap: 4px; text-align: center; }
.parts b, .code { font: 600 15px/1.4 Consolas, monospace; color: #244b99; }
.parts span { color: #8b9bb2; font-size: 16px; }
.code { user-select: all; overflow-wrap: anywhere; }
.issued { padding: 14px 20px; background: #edf9f3; border-radius: 8px; color: #146b49; }
.issued .code { color: inherit; font-size: 17px; }
.history-toolbar { margin-bottom: 16px; }
.history-toolbar h2 { margin: 0; font-size: 16px; font-weight: 600; }
.count { color: #62738c; font-size: 13px; }
.search-tools { margin-left: auto; }
.search-tools .el-input { width: 234px; }
.empty {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 42px 0;
  font-size: 14px;
  line-height: 1.6;
  color: #68788f;
}
.empty strong { font-size: 15px; color: #374962; }
.empty .el-icon { color: #7895cd; }
.invalid { color: #935500; }
@container (max-width: 900px) {
  .selection { gap: 14px; }
  .example { width: 100%; }
  .parts div { display: flex; align-items: baseline; gap: 6px; }
}
@container (max-width: 640px) {
  .number-panel { padding: 16px; }
  .type-control, .search-tools { width: 100%; }
  .type-control label { flex-basis: 100%; }
  .type-control .el-select, .search-tools .el-input { flex: 1; min-width: 156px; }
  .example { gap: 10px; }
  .parts div { display: grid; }
  .parts { gap: 10px; }
}
</style>
