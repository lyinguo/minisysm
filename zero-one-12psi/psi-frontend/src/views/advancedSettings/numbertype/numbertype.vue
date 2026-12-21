<template>
  <section class="number-center" aria-label="单据编号查询">
    <header>
      <div><h2>单据编号查询</h2>
        <p>开单时自动生成编号，保存后不可更改。可在这里查找和复制单号。</p>
      </div>
      <el-radio-group v-model="archive" aria-label="编号来源" @change="resetList">
        <el-radio-button :value="false">已保存单据</el-radio-button>
        <el-radio-button :value="true">历史领号</el-radio-button>
      </el-radio-group>
    </header>
    <div class="tools" role="search" aria-label="查询编号记录">
      <label>单据类型
        <el-select v-model="selectedType" filterable placeholder="输入单据类型" aria-label="单据类型" @change="resetList">
          <el-option-group v-for="group in documentTypes" :key="group.label" :label="group.label">
            <el-option v-for="item in group.children" :key="item.value" :label="item.label" :value="item.value" />
          </el-option-group>
        </el-select>
      </label>
      <label class="keyword">单据编号
        <el-input v-model="keyword" clearable :prefix-icon="Search" maxlength="48"
          placeholder="输入完整编号或部分字符" @input="scheduleSearch" @keyup.enter="search" @clear="search" />
      </label>
      <el-button type="primary" :icon="Search" @click="search">查询</el-button>
      <el-button :icon="Refresh" @click="resetList">重置</el-button>
    </div>
    <el-alert v-if="archive" type="info" :closable="false" show-icon
      title="这里仅保留过去手动领取的编号。领过号不代表已开单，新单请到「已保存单据」查询。" />
    <div class="table-title"><strong>{{ selectedName }} · {{ archive ? '历史领号' : '已保存单据' }}</strong>
      <span v-if="!loadError && !loading" class="count">共 {{ total }} 条</span>
      <el-button link type="primary" :icon="Refresh" @click="reload">刷新</el-button>
    </div>
    <el-alert v-if="loadError" type="error" :closable="false" :title="loadError" show-icon>
      <el-button link type="primary" @click="reload">重新加载</el-button>
    </el-alert>
    <el-table v-else :data="rows" v-loading="loading" :key="selectedType + archive">
      <el-table-column :label="archive ? '历史编号' : '单据编号'" min-width="180">
        <template #default="{ row }"><span class="code">{{ row.code || '编号信息不完整' }}</span></template>
      </el-table-column>
      <el-table-column v-if="archive" prop="serial" label="流水号" min-width="82" />
      <el-table-column :label="archive ? '领号日期' : '单据日期'" min-width="116">
        <template #default="{ row }">{{ row.date || '日期缺失' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="96" align="center">
        <template #default="{ row }">
          <el-button link type="primary" :disabled="!row.code" :icon="CopyDocument" @click="copy(row.code)">复制</el-button>
        </template>
      </el-table-column>
      <template #empty>
        <div v-if="!loading" class="empty">
          <strong>{{ keyword.trim() ? '没有匹配的编号' : '暂无' + selectedName + (archive ? '历史领号' : '记录') }}</strong>
          <el-button v-if="keyword.trim()" link type="primary" @click="resetList">清空搜索</el-button>
          <span v-else-if="!archive">保存{{ selectedName }}后，可在此查询编号。</span>
        </div>
      </template>
    </el-table>
    <el-pagination v-if="!loadError && total > 10" :current-page="page" :page-size="pageSize"
      :total="total" :page-sizes="[10, 20, 50]" layout="sizes, prev, pager, next"
      @update:current-page="goTo" @update:page-size="resize" />
  </section>
</template>

<script setup lang="ts">
import { computed, onActivated, onBeforeUnmount, onMounted, ref } from 'vue'
import { CopyDocument, Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { queryAllDocument } from '@/apis/advancedSettings/numbertype'
import { documentTypes, toRecord, type NumberRecord } from './numbering'

const selectedType = ref('CGDD')
const options = documentTypes.flatMap(group => group.children)
const selectedName = computed(() => options.find(item => item.value === selectedType.value)?.label)
const archive = ref(false)
const rows = ref<NumberRecord[]>([])
const keyword = ref('')
const page = ref(1)
const total = ref(0)
const pageSize = ref(10)
const loading = ref(false)
const loadError = ref('')
let lastRequest = 0
let timer: ReturnType<typeof setTimeout> | undefined

function resetList() {
  keyword.value = ''
  search()
}
function search() { goTo(1) }
function goTo(value: number) { page.value = value; reload() }
function resize(value: number) { pageSize.value = value; search() }
function scheduleSearch() {
  clearTimeout(timer)
  ++lastRequest
  loading.value = true
  timer = setTimeout(search, 280)
}

async function reload() {
  clearTimeout(timer)
  const request = ++lastRequest
  const type = selectedType.value
  const historical = archive.value
  loadError.value = ''
  loading.value = true
  rows.value = []
  try {
    const result = await queryAllDocument({
      NumberType: type, pageIndex: page.value, pageSize: pageSize.value, keyword: keyword.value.trim()
    }, historical)
    if (request !== lastRequest) return
    if (result.code !== 10000 || !result.data) throw new Error()
    total.value = result.data.total
    const last = Math.max(1, Math.ceil(total.value / pageSize.value))
    if (page.value > last) { goTo(last); return }
    rows.value = (result.data.rows ?? []).map(item => toRecord(item, type, historical))
  } catch {
    if (request === lastRequest) {
      total.value = 0
      loadError.value = '无法查询' + selectedName.value + '编号，请刷新后重试。'
    }
  } finally {
    if (request === lastRequest) loading.value = false
  }
}

async function copy(code: string) {
  try {
    await navigator.clipboard.writeText(code)
    ElMessage.success('编号已复制')
  } catch {
    ElMessage.warning('浏览器无法自动复制，请选中编号手动复制。')
  }
}

onMounted(reload)
onActivated(() => { if (!loading.value) reload() })
onBeforeUnmount(() => { clearTimeout(timer); ++lastRequest })
</script>

<style scoped>
.number-center { min-width: 0; padding: 22px; background: #fff; border: 1px solid var(--psi-border); border-radius: 12px; color: #25364e; }
header, .tools, .table-title { display: flex; align-items: center; flex-wrap: wrap; gap: 12px; }
header { justify-content: space-between; }
h2 { font-size: 18px; margin: 0; }
p, .count, .empty { color: #586981; font-size: 13px; }
p { margin: 6px 0 0; }
.tools { margin: 20px 0; align-items: end; padding: 16px; background: #f5f8fb; border-radius: 10px; }
.tools label { display: grid; gap: 6px; font-size: 13px; min-width: 0; flex: 1 1 185px; max-width: 250px; }
.tools .keyword { flex-basis: 248px; max-width: 395px; }
.tools .el-button { margin: 0; }
.table-title { margin: 18px 0 12px; font-size: 15px; }
.table-title .el-button { margin-left: auto; }
.code { user-select: all; overflow-wrap: anywhere; font: 600 14px/1.5 Consolas, monospace; color: #244b99; }
.empty { display: grid; justify-items: center; padding: 36px 0; line-height: 1.8; gap: 6px; }
.el-pagination { margin-top: 16px; justify-content: flex-end; flex-wrap: wrap; }
</style>
