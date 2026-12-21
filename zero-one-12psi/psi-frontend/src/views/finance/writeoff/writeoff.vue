<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { navigationEntries } from '@/utils/workspaceNavigation'

const router = useRouter()
const user = useUserStore()
const allowed = computed(() => new Set(navigationEntries(user.menus || [], path => {
  const match = router.resolve(path)
  return match.matched.length > 0 && match.name !== 'NotFound'
}).map(entry => entry.path)))
const choices = [
  { path: '/receipt-order', title: '收到客户货款', action: '去收款单',
    detail: '查找已有收款草稿或新建一笔，核对销售单号、退货抵扣和实际到账金额。' },
  { path: '/payment-order', title: '付给供应商货款', action: '去付款单',
    detail: '查找已有付款草稿或新建一笔，核对采购单号、退货抵扣和实际付款金额。' },
  { path: '/writeoff-order-report', title: '查以前的独立核销单', action: '查核销记录',
    detail: '按单号、日期或往来单位查询。收付款时分配的金额，请回收款单或付款单查。' }
]
const visible = computed(() => choices.filter(item => allowed.value.has(item.path)))
</script>

<template>
  <section class="settlement-paths">
    <h2>这笔钱要结清哪些单据？</h2>
    <p>按实际收付选择业务。保存草稿后点“核对结算方案”，逐张检查分配金额，再确认核销。</p>
    <article v-for="item in visible" :key="item.path">
      <div><h3>{{ item.title }}</h3><p>{{ item.detail }}</p></div>
      <el-button type="primary" plain @click="router.push(item.path)">{{ item.action }}</el-button>
    </article>
    <el-empty v-if="!visible.length" description="当前账号没有收款、付款或查看核销记录的权限" />
    <aside>原单已登记的实收或实付不要再录一次。没有新收付款的预收、预付或应收应付互抵，暂不支持在这里过账，请交财务核对。</aside>
  </section>
</template>

<style scoped>
.settlement-paths { padding: clamp(14px, 3vw, 30px); background: var(--el-bg-color); border-radius: 12px; }
h2, h3, p { margin: 0; }
h2 { font-size: 19px; }
h3 { font-size: 16px; }
p, aside { margin-top: 8px; color: var(--el-text-color-regular); line-height: 1.7; }
article { display: flex; flex-wrap: wrap; align-items: center; gap: 16px; justify-content: space-between; padding: 20px 0; border-bottom: 1px solid var(--el-border-color-lighter); }
article div { flex: 1 1 460px; }
article button { min-width: 122px; }
aside { margin-top: 18px; padding: 12px 16px; background: var(--el-fill-color-light); border-radius: 8px; }
</style>
