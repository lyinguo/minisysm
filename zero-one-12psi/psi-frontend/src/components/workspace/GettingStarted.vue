<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { Box, ShoppingCart, Sell, Wallet } from '@element-plus/icons-vue'
import { navigationEntries } from '@/utils/workspaceNavigation'
const props = defineProps<{ trade: 'sales' | 'purchase' }>()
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
  { title: '买卖什么？', icon: Box, links: [
    { label: '添加商品', path: '/product-manage' },
    { label: '商品分类', path: '/product-category' }
  ] },
  { title: '和谁做生意？', icon: ShoppingCart, links: [
    { trade: 'purchase', label: '添加供应商', path: '/supplier-manage' },
    { trade: 'sales', label: '添加客户', path: '/customer-manage' }
  ] },
  { title: '货放在哪？', icon: Sell, links: [
    { label: '设置仓库', path: '/warehouse-manage' },
    { label: '查看库存', path: '/inventory-query' }
  ] },
  { title: '钱从哪收付？', icon: Wallet, links: [
    { label: '设置资金账户', path: '/fund-account' }
  ] }
]
const cards = computed(() =>
  workflows
    .map((card) => ({ ...card, links: card.links.filter((link) => allowed.value.has(link.path) && (!('trade' in link) || link.trade === props.trade)) }))
    .filter((card) => card.links.length)
)
</script>
<template>
  <section class="getting-started" aria-label="开单前的准备">
    <p v-if="cards.length">已有的资料可以直接用。缺哪项就点哪项，补好后回工作台开单。</p>
    <article v-for="card in cards" :key="card.title" class="workflow-card">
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
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 210px), 1fr));
  gap: 8px 18px;
}
p { grid-column: 1 / -1; font-size: 13px; margin-top: 8px; color: var(--psi-muted); }
.workflow-card {
  display: flex;
  gap: 15px;
  align-items: center;
  padding: 13px 0;
  flex: 1;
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
</style>
