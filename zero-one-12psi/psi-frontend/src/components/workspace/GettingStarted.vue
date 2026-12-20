<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { Box, ShoppingCart, Sell, Wallet } from '@element-plus/icons-vue'
import { navigationEntries } from '@/utils/workspaceNavigation'
const router = useRouter()
const store = useUserStore()
const allowed = computed(
  () =>
    new Set(
      navigationEntries(
        store.menus || [],
        (path) =>
          router.resolve(path).matched.length > 0 && router.resolve(path).name !== 'NotFound'
      ).map((entry) => entry.path)
    )
)
const workflows = [
  {
    title: '基础资料',
    icon: Box,
    detail: '先有商品、往来单位和仓库，开单时才有内容可选。',
    links: [
      { label: '商品', path: '/product-manage' },
      { label: '客户', path: '/customer-manage' },
      { label: '供应商', path: '/supplier-manage' },
      { label: '仓库', path: '/warehouse-manage' }
    ]
  },
  {
    title: '采购进货',
    icon: ShoppingCart,
    detail: '选供应商和商品，录入采购业务，再核对入库和付款。',
    links: [
      { label: '采购订单', path: '/purchase-booking' },
      { label: '采购单', path: '/purchase-order' },
      { label: '采购汇总', path: '/report/purchase/summary' }
    ]
  },
  {
    title: '销售出货',
    icon: Sell,
    detail: '选客户和商品，录入销售业务，再核对出库和收款。',
    links: [
      { label: '销售订单', path: '/sales-booking' },
      { label: '销售单', path: '/sales-order' },
      { label: '销售汇总', path: '/report/sales/summary' }
    ]
  },
  {
    title: '库存与资金',
    icon: Wallet,
    detail: '库存按仓库和商品查询，往来收付款在资金业务中处理。',
    links: [
      { label: '查库存', path: '/inventory-query' },
      { label: '收款', path: '/receipt-order' },
      { label: '付款', path: '/payment-order' },
      { label: '资金账户', path: '/fund-account' }
    ]
  }
]
const cards = computed(() =>
  workflows
    .map((card) => ({ ...card, links: card.links.filter((link) => allowed.value.has(link.path)) }))
    .filter((card) => card.links.length)
)
</script>
<template>
  <section class="getting-started" aria-label="业务使用入口">
    <h2>业务入口</h2>
    <article v-for="card in cards" :key="card.title" class="workflow-card" :title="card.detail">
      <span class="workflow-icon"
        ><el-icon><component :is="card.icon" /></el-icon
      ></span>
      <div>
        <h3>{{ card.title }}</h3>
        <div class="workflow-links">
          <button
            v-for="link in card.links"
            :key="link.path"
            type="button"
            @click="router.push(link.path)"
          >
            {{ link.label }}
          </button>
        </div>
      </div>
    </article>
    <p v-if="!cards.length">当前账号暂无业务入口，请联系管理员分配菜单权限。</p>
  </section>
</template>
<style scoped>
.getting-started {
  display: flex;
  flex-direction: column;
}
h2 {
  font-size: 17px;
  font-weight: 650;
  margin-bottom: 8px;
}
.workflow-card {
  display: flex;
  gap: 15px;
  align-items: center;
  padding: 13px 0;
  flex: 1;
}
.workflow-card + .workflow-card {
  border-top: 1px solid #ebf0f2;
}
.workflow-card:last-of-type {
  padding-bottom: 1px;
}
.workflow-icon {
  display: grid;
  place-items: center;
  flex: none;
  border-radius: 12px;
  width: 42px;
  height: 42px;
  font-size: 22px;
  background: #edf3fd;
  color: #4576c2;
}
.workflow-card:nth-of-type(2) .workflow-icon {
  background: #e4f6f1;
  color: #098572;
}
.workflow-card:nth-of-type(3) .workflow-icon {
  background: #fff4e5;
  color: #b8761e;
}
.workflow-card:nth-of-type(4) .workflow-icon {
  background: #f0edfb;
  color: #8062b5;
}
h3 {
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 4px;
  color: var(--psi-ink);
}
.workflow-links {
  display: flex;
  flex-wrap: wrap;
  gap: 3px 16px;
}
.workflow-links button {
  background: none;
  border: none;
  padding: 0;
  font-size: 13px;
  color: #58707f;
  line-height: 1.7;
  cursor: pointer;
}
.workflow-links button:hover {
  color: var(--psi-accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}
@media (max-width: 1050px) and (min-width: 700px) {
  .getting-started {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0 10px;
  }
  h2 {
    grid-column: 1/-1;
  }
  .workflow-card:nth-of-type(2) {
    border-top: 0;
  }
  .workflow-card:last-of-type {
    padding-bottom: 13px;
  }
}
</style>
