<template>
  <section class="verification-page">
    <h2>数据核准</h2>
    <p>仅核对已存记录，不会改写原单、资金和库存。同一记录可能涉及多项问题。</p>
    <div class="check-toolbar">
      <el-select v-model="kind" aria-label="核对项目" @change="load(1)">
        <el-option v-for="opt in audits" :key="opt.kind" :value="opt.kind" :label="opt.title" />
      </el-select>
      <el-button type="primary" :loading="loading" @click="load(1)">重新核对</el-button>
      <el-button @click="router.push(active.path)">{{ active.action }}</el-button>
    </div>
    <el-alert
      :title="failure || active.hint"
      :type="failure ? 'error' : 'info'"
      :closable="false"
    />
    <template v-if="!failure">
      <el-table
        v-loading="loading"
        :data="rows"
        :empty-text="loading ? '核对中' : '本项没有发现异常'"
        stripe
      >
        <el-table-column label="来源" prop="subject" min-width="108" />
        <el-table-column label="名称或编号" prop="label" min-width="170" />
        <el-table-column label="核对原因" prop="reason" min-width="230" />
        <el-table-column label="记录 ID" prop="recordId" min-width="210" />
        <el-table-column v-if="kind === 'roles'" fixed="right" label="处理" width="118">
          <template #default="{ row }">
            <el-button
              link
              type="primary"
              @click="router.push({ path: '/user-manage', query: { reviewRole: row.recordId } })"
              >核对角色</el-button
            >
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        layout="total, prev, pager, next"
        :pager-count="5"
        :page-size="25"
        :total="total"
        :current-page="page"
        @current-change="load"
      />
    </template>
    <div class="verification-links">
      <el-card v-for="item in checks" :key="item.path" shadow="hover">
        <template #header>{{ item.title }}</template>
        <p>{{ item.description }}</p>
        <el-button type="primary" @click="router.push(item.path)">{{ item.action }}</el-button>
      </el-card>
    </div>
    <el-card>
      <template #header>核对顺序</template>
      <ol>
        <li>查看商品库存余额，确认商品及仓库的当前数量。</li>
        <li>查看商品收发明细，核对入库、出库和调拨记录。</li>
        <li>查看收发汇总及操作日志，定位差异对应的单据和操作。</li>
        <li>发现差异时先核实原单据，不要直接将报表汇总数作为库存修改值。</li>
      </ol>
    </el-card>
  </section>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'

import { computed, ref, onMounted } from 'vue'
import { useHttp } from '@/plugins/http'
const router = useRouter()
const http = useHttp()
const audits = [
  {
    kind: 'stock',
    title: '库存与商品、仓库',
    hint: '先核实商品类型和所属仓库，再凭盘点记录处理差异。',
    path: '/inventory-query',
    action: '查分仓库存'
  },
  {
    kind: 'lines',
    title: '单据与明细',
    hint: '按记录 ID 找原始单据和备份。不要按重复单号拼接商品。',
    path: '/operation-log',
    action: '查操作记录'
  },
  {
    kind: 'proof',
    title: '已审核单据缺凭据',
    hint: '先核对原始交易、收付款和库存流水，避免再次入账。',
    path: '/operation-log',
    action: '查操作记录'
  },
  {
    kind: 'cash',
    title: '账户与资金流水',
    hint: '复算按期初加收入减支出。请核对迁移时点、原始对账单和调整记录。',
    path: '/fund-account',
    action: '查资金账户'
  },
  {
    kind: 'roles',
    title: '账号角色失效',
    hint: '确认人员岗位后，在用户管理重新分配有效角色。',
    path: '/user-manage',
    action: '管理账号'
  },
  {
    kind: 'numbers',
    title: '同类编号重复',
    hint: '按资料或单据类型检查非空编号，核对组织和原始记录 ID。',
    path: '/doc-numbering',
    action: '查单据编号'
  },
  {
    kind: 'supply',
    title: '异常供货关系',
    hint: '确认实际供货组织，在对应组织维护商品供货商。',
    path: '/product-manage',
    action: '管理商品'
  }
]
const kind = ref('stock')
const active = computed(() => audits.find((item) => item.kind === kind.value) || audits[0])
const page = ref(1),
  total = ref(0),
  loading = ref(false),
  failure = ref('')
type Entry = { subject: string; recordId: string; reason: string; label: string }
const rows = ref<Entry[]>([])
let version = 0
async function load(index: number) {
  const id = ++version
  loading.value = true
  failure.value = ''
  rows.value = []
  page.value = index
  try {
    const result = await http.get<{ rows: Entry[]; total: number }>(
      '/homepage/system/reconciliation',
      { kind: kind.value, page: index }
    )
    if (version !== id) return
    if (result.code !== 10000 || !Array.isArray(result.data?.rows)) throw new Error()
    rows.value = result.data.rows
    total.value = result.data.total
  } catch {
    if (version === id) failure.value = '未完成核对，请确认系统管理员权限及服务状态后重试。'
  } finally {
    if (version === id) loading.value = false
  }
}
onMounted(() => load(1))
const checks = [
  {
    title: '商品库存余额',
    description: '按商品、仓库查看当前库存数量和成本。',
    path: '/report/warehouse/inventory-summary',
    action: '查看库存余额'
  },
  {
    title: '商品收发明细',
    description: '追查单据对应的出入库数量及结存记录。',
    path: '/report/warehouse/receipt-detail',
    action: '查看收发明细'
  },
  {
    title: '商品收发汇总',
    description: '核对采购、销售、调拨及其他出入库的汇总变化。',
    path: '/report/warehouse/receipt-summary',
    action: '查看收发汇总'
  },
  {
    title: '操作日志',
    description: '辅助核对单据修改、审核及反审核的操作记录。',
    path: '/operation-log',
    action: '查看操作日志'
  }
]
</script>

<style scoped>
.verification-page {
  padding: 20px;
  height: 100%;
  overflow: auto;
  box-sizing: border-box;
}
h2 {
  margin: 0 0 16px;
}
.verification-links {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 16px;
  margin: 20px 0;
}
.check-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 12px 0;
}
.check-toolbar .el-select {
  width: 220px;
}
.el-pagination {
  margin: 10px 0;
  overflow: auto;
}
p {
  color: #606266;
}
li {
  margin: 10px 0;
  line-height: 1.6;
}
</style>
