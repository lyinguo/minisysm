<template>
  <el-result v-if="ustore.sessionEnded" icon="warning" title="当前登录已结束">
    <template #extra>
      <el-button type="primary" @click="router.replace('/login')">重新登录</el-button>
    </template>
  </el-result>
  <template v-else>
  <div class="header-row">
    <!-- 应用信息栏 -->
    <div class="header-title" :class="{ 'is-collapsed': isCollapse }">
      <BrandMark v-show="!isCollapse" class="app-icon" />
      <el-text v-show="!isCollapse" class="app-name" :title="appName">{{ appName }}</el-text>
      <el-button
        v-show="isCollapse"
        link
        class="collapse-btn"
        aria-label="展开导航"
        icon="IconExpand"
        @click="isCollapse = !isCollapse"
      ></el-button>
    </div>
    <!-- 导航栏 -->
    <div class="header-nav">
      <el-button
        v-if="!isCollapse"
        link
        class="collapse-btn"
        aria-label="收起导航"
        icon="IconFold"
        @click="isCollapse = true"
      />
      <div class="location" aria-label="当前路径">
        <template v-if="groupName !== pageTitle">
          <span>{{ groupName }}</span
          ><el-icon><ArrowRight /></el-icon>
        </template>
        <strong>{{ pageTitle }}</strong>
      </div>
      <el-button v-if="!ustore.followupOnly && route.path !== indexPath" link class="back-home" aria-label="返回工作台"
        :icon="House" @click="navigate(indexPath)">工作台</el-button>
      <NavigationSearch v-if="!ustore.followupOnly" @navigate="navigateFromSearch" />
      <el-tooltip content="重新加载当前页面" effect="light" placement="bottom">
        <el-button link class="nav-btn" aria-label="刷新当前页面" @click="handleReload">
          <el-icon size="18">
            <IconReset />
          </el-icon>
        </el-button>
      </el-tooltip>
      <el-dropdown trigger="click" @command="handleCommand">
        <span class="user-dropdown">
          <el-avatar :size="33" :src="user?.avatar">{{
            user?.username?.slice(0, 1).toUpperCase() || '访'
          }}</el-avatar>
          <span class="user-name">{{ user?.username || '游客' }}</span>
          <el-icon class="el-icon--right">
            <ArrowDown />
          </el-icon>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="logout" divided>
              <el-icon>
                <IconSwitchButton />
              </el-icon>
              <span style="margin-left: 8px">退出登录</span>
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>
  </div>
  <div class="content-row">
    <!-- 侧边菜单栏 -->
    <el-menu
      ref="sidebar"
      class="sidebar-menu"
      aria-label="业务功能导航"
      :collapse="isCollapse"
      :default-active="menuActivePath"
      active-text-color="#fff"
      text-color="#c1d3d9"
      background-color="#112c37"
      unique-opened
      :collapse-transition="false"
      @select="handleMenuSelect"
    >
      <el-menu-item v-if="!ustore.followupOnly" :index="indexPath">
        <el-icon>
          <IconHomeFilled />
        </el-icon>
        <span>工作台</span>
      </el-menu-item>
      <el-menu-item index="/work-tasks">
        <el-icon><Tickets /></el-icon>
        <span>{{ ustore.followupOnly ? '我的任务' : '任务表' }}</span>
      </el-menu-item>
      <!-- 菜单为空时的提示 -->
      <el-menu-item v-if="!ustore.followupOnly && menus.length === 0" disabled>
        <el-icon>
          <IconWarning />
        </el-icon>
        <span style="color: #909399; font-size: 12px">暂无菜单权限</span>
      </el-menu-item>

      <el-sub-menu v-for="item in sidebarMenus" :key="item.id" :class="{ 'settings-group': item.settings }" :index="item.id + 'submenu'">
        <template #title>
          <el-icon>
            <component :is="groupIcons[item.text] || menuIcon(item.icon)" />
          </el-icon>
          <span>{{ item.text }}</span>
        </template>

        <el-menu-item-group>
          <!-- 处理二级菜单项 -->
          <template v-for="i in item.children" :key="i.id">
            <!-- 如果有三级子菜单，渲染为 sub-menu -->
            <el-sub-menu v-if="i.children && i.children.length > 0" :index="i.id + 'submenu'">
              <template #title>
                <div class="sub-menu-title">
                  <div class="sub-menu-title-left">
                    <el-icon>
                      <component :is="menuIcon(i.icon)" />
                    </el-icon>
                    <span>{{ i.text }}</span>
                  </div>
                  <el-button
                    v-if="i.hasReport && isNavigableMenuPath(reportPath(i))"
                    :aria-label="i.text + reportAction(i)"
                    :title="documentTask(reportPath(i))?.purpose || i.text + '报表'"
                    class="sub-menu-report-btn"
                    type="primary"
                    size="small"
                    text
                    @click.stop="openReport(i)"
                  >
                    {{ reportAction(i) }}
                  </el-button>
                </div>
              </template>

              <!-- 三级菜单项 -->
              <el-menu-item
                v-for="j in i.children"
                :key="j.id"
                :index="j.href || ''"
                :disabled="!isNavigableMenuPath(j.href)"
              >
                <el-icon>
                  <component :is="menuIcon(j.icon)" />
                </el-icon>
                {{ j.text }}
              </el-menu-item>
            </el-sub-menu>

            <!-- 如果没有子菜单，直接渲染为 menu-item -->
            <el-menu-item
              v-else
              :index="i.href || ''"
              :disabled="!isNavigableMenuPath(i.href)"
              :class="i.hideReport ? 'menu-item-centered' : 'menu-item-with-report'"
            >
              <div class="menu-item-content">
                <div class="menu-item-left">
                  <el-icon>
                    <component :is="menuIcon(i.icon)" />
                  </el-icon>
                  <span>{{ i.text }}</span>
                  <small v-if="tradePurpose(i.href)" class="trade-purpose">{{ tradePurpose(i.href) }}</small>
                </div>
                <el-button
                  v-if="i.hasReport && isNavigableMenuPath(reportPath(i))"
                  :aria-label="i.text + reportAction(i)"
                  :title="documentTask(reportPath(i))?.purpose || i.text + '报表'"
                  class="report-btn"
                  type="primary"
                  size="small"
                  text
                  @click.stop="openReport(i)"
                >
                  {{ reportAction(i) }}
                </el-button>
              </div>
            </el-menu-item>
          </template>
        </el-menu-item-group>
      </el-sub-menu>
    </el-menu>
    <!-- 主内容区 -->
    <div class="main" :aria-busy="navigating || pendingReads > 0">
      <div
        v-if="navigating || pendingReads"
        class="navigation-progress"
        role="status"
        aria-label="正在加载页面"
      ></div>
      <!-- 标签栏 -->
      <el-tabs
        :model-value="route.path"
        type="border-card"
        :before-leave="beforeLeave"
        @tab-click="onTabClick"
        @tab-remove="closeTab"
      >
        <!-- 首页标签页 -->
        <el-tab-pane v-if="!ustore.followupOnly" :name="indexPath" style="height: 0">
          <template #label>
            <el-icon>
              <IconHomeFilled />
            </el-icon>
            <span style="padding-left: 5px">工作台</span>
          </template>
        </el-tab-pane>

        <!-- 动态标签页 -->
        <el-tab-pane
          v-for="item in tabs"
          :key="item.path"
          :label="item.label"
          :name="item.path"
          closable
          style="height: 0"
        />

        <!-- 操作标签页 -->
        <el-tab-pane style="height: 0" name="tab-operation">
          <template #label>
            <el-dropdown trigger="click">
              <el-button class="operation-icon" aria-label="管理页签" type="info" link>
                <el-icon size="18">
                  <IconOperation />
                </el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item
                    :disabled="tabs.length == 0"
                    icon="IconCloseBlod"
                    @click="handleClose(1)"
                  >
                    关闭所有标签页
                  </el-dropdown-item>
                  <el-dropdown-item
                    :disabled="route.path == indexPath || tabstore.getTabIndex(route.path) == 0"
                    icon="IconCloseBlod"
                    @click="handleClose(2)"
                  >
                    关闭当前标签页左边
                  </el-dropdown-item>
                  <el-dropdown-item
                    :disabled="tabstore.getTabIndex(route.path) == tabs.length - 1"
                    icon="IconCloseBlod"
                    @click="handleClose(3)"
                  >
                    关闭当前标签页右边
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </template>
        </el-tab-pane>
      </el-tabs>

      <PageGuide v-if="route.path !== indexPath && route.name !== 'WorkTasks'">
        <TradeScope v-if="!ustore.followupOnly && user && ['/purchase-booking','/sales-booking','/purchase-order','/sales-order'].includes(route.path)"
          :actor="String(user.id)" :sales="route.path.startsWith('/sales-')" />
      </PageGuide>
      <WorkspacePages />
    </div>
  </div>
  </template>
</template>

<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter, type RouteLocationNormalized } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useUserStore } from '@/stores/user'
import { useTabStore } from '@/stores/tab'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  ArrowDown,
  Tickets,
  ArrowRight,
  Setting,
  Operation,
  ShoppingCart,
  Sell,
  House,
  Wallet,
  DataAnalysis
} from '@element-plus/icons-vue'
import BrandMark from '@/components/workspace/BrandMark.vue'
import type { MenuInstance, TabPaneName, TabsPaneContext } from 'element-plus'
import type { Menu } from '@/apis/login/type'
import { menuIcon } from '@/components/workspace/menuIcons'
import TradeScope from '@/components/workspace/TradeScope.vue'
import WorkspacePages from '@/components/workspace/WorkspacePages.vue'
import { documentTask, pageLabel, reportPath, tradePurpose } from '@/utils/documentTasks'
import { dailyMenus, usageGuide } from '@/utils/workspaceNavigation'
import { invalidateOptions, observeOptions } from '@/apis/optionCache'
import { resetWorkspace } from '@/stores/resetWorkspace'
import { pendingReads } from '@/plugins/http'
import NavigationSearch from '@/components/workspace/NavigationSearch.vue'
import PageGuide from '@/components/workspace/PageGuide.vue'
// 应用名称
import { clearSettings, refreshSettings, workspaceSettings } from '@/composables/useBusinessSettings'
const appName = computed(() => workspaceSettings.value.name || import.meta.env.VITE_APP_TITLE || '进销存管理系统')
onUnmounted(clearSettings)
// 当前用户信息
const ustore = useUserStore()
if (!ustore.followupOnly) void refreshSettings().catch(() => undefined)
// 用户信息提示
const { user, menus } = storeToRefs(ustore)
const groupIcons: Record<string, typeof Setting> = {
  系统配置: Setting,
  基础资料: Operation,
  系统管理: Setting,
  采购管理: ShoppingCart,
  销售管理: Sell,
  仓库管理: House,
  资金管理: Wallet,
  报表管理: DataAnalysis
}
const settingsGroups = new Set(['系统配置', '系统参数', '系统管理'])
const sidebarMenus = computed(() =>
  dailyMenus(menus.value).map((group) => ({
    ...group,
    settings: settingsGroups.has(group.text),
    children: group.children || []
  })).sort((a, b) => Number(a.settings) - Number(b.settings))
)
// 菜单是是否折叠
const isCollapse = ref(typeof window !== 'undefined' && window.innerWidth < 1000)
const compactScreen =
  typeof window === 'undefined' ? undefined : window.matchMedia?.('(max-width: 999px)')
function adaptSidebar(event: MediaQueryListEvent) {
  isCollapse.value = event.matches
}
compactScreen?.addEventListener('change', adaptSidebar)
onUnmounted(() => compactScreen?.removeEventListener('change', adaptSidebar))
// 监听菜单变化，如果菜单为空则提示用户
const hasShownEmptyMenuWarning = ref(false)
watch(
  menus,
  (newMenus) => {
    // 只在菜单加载完成且为空时提示一次
    if (!ustore.followupOnly && newMenus.length === 0 && ustore.isLoaded && !hasShownEmptyMenuWarning.value) {
      ElMessage.warning({
        message: '当前用户暂无菜单权限，请联系管理员分配权限',
        duration: 5000
      })
      hasShownEmptyMenuWarning.value = true
    }
  },
  { immediate: true }
)
// 路由数据
const router = useRouter()
const route = useRoute()
// 标签页数据
const groupName = computed(() => usageGuide(route.path).group)
const pageTitle = computed(() =>
  route.path === '/dashboard' ? '工作台' : pageLabel(route.path, String(route.meta.label || groupName.value))
)
const tabstore = useTabStore()
const stopOptionEvents = observeOptions()
const { tabs, indexPath } = storeToRefs(tabstore)
const sidebar = ref<MenuInstance>()
const navigating = ref(false)
let pendingRoute: RouteLocationNormalized | undefined
const stopStart = router.beforeEach((to) => {
  pendingRoute = to
  navigating.value = true
})
function finishNavigation(to: RouteLocationNormalized) {
  if (pendingRoute === to) {
    pendingRoute = undefined
    navigating.value = false
  }
}
const stopFinish = router.afterEach((to) => finishNavigation(to))
const stopError = router.onError((_error, to) => {
  if (pendingRoute && pendingRoute !== to) return
  finishNavigation(to)
  ElMessage.error('页面未能加载，已保留当前页面，请重试')
})
onUnmounted(() => {
  stopStart()
  stopFinish()
  stopError()
  // 子页面卸载时可能回写草稿，退出后最后清理一次。
  stopOptionEvents()
  if (ustore.getToken == null) resetWorkspace()
})

function reportAction(item: Menu) {
  return documentTask(reportPath(item)) ? '查单' : '报表'
}

const menuActivePath = computed(() => {
  const items = menus.value.flatMap((group) => group.children || [])
  const parent = items.find((item) => item.hasReport && reportPath(item) === route.path)
  return parent?.href || route.path
})

// 只有路由真正生效后才添加标签。取消、失败、重定向均不会提前卸载旧页面。
watch(
  () => route.fullPath,
  (fullPath) => {
    const label = pageTitle.value
    tabstore.syncRouteTab(route.path, label, fullPath)
    if (window.innerWidth <= 720) isCollapse.value = true
  },
  { immediate: true }
)

function isNavigableMenuPath(href?: string): href is string {
  if (!href?.startsWith('/') || href.startsWith('//') || href.startsWith('/#')) return false
  const target = router.resolve(href)
  const record = target.matched[target.matched.length - 1]
  return target.name !== 'NotFound' && Boolean(record?.components?.default || record?.redirect)
}

function navigateFromSearch(address: string) {
  // The user may have cleared or changed a local filter after following a number.
  if (address === route.fullPath && route.query.number && address.includes('?number=')) {
    tabstore.bumpViewKey()
    return
  }
  void navigate(address)
}

async function navigate(path: string) {
  if (!isNavigableMenuPath(path)) {
    ElMessage.warning('该菜单没有可用的页面，请检查菜单地址')
    return false
  }
  try {
    // 再点当前页也需要通知路由，取消尚在加载的上一次跳转。
    const failure = await router.push(path === route.path ? route.fullPath : path)
    return !failure
  } catch {
    // 路由加载异常由 onError 统一提示。
    return false
  }
}

function handleMenuSelect(path: string) {
  // Element Plus 在 select 事件前就高亮了目标，先恢复到已生效的菜单。
  sidebar.value?.updateActiveIndex(menuActivePath.value)
  void navigate(path)
}

function openReport(item: Menu) {
  void navigate(reportPath(item))
}

// 由实际路由决定选中状态，包括离开确认被取消的情况。
function beforeLeave(name: TabPaneName) {
  return name === route.path
}

function tabAddress(path: string) {
  return tabs.value.find((tab) => tab.path === path)?.fullPath || path
}

function onTabClick(pane: TabsPaneContext) {
  if (pane.paneName !== 'tab-operation') void navigate(tabAddress(String(pane.paneName)))
}

async function closeTab(name: TabPaneName) {
  const path = String(name)
  if (route.path === path) {
    const previous = tabs.value[tabstore.getTabIndex(path) - 1]
    if (!(await navigate(previous?.fullPath || previous?.path || indexPath.value))) return
  }
  tabstore.remTab(path)
}

async function handleClose(type: number) {
  if (type === 1) {
    if (route.path !== indexPath.value && !(await navigate(indexPath.value))) return
    tabstore.reset()
  } else if (type === 2) {
    tabstore.remBeforeTab(route.path)
  } else if (type === 3) {
    tabstore.remAfterTab(route.path)
  }
}
/** Reload only the current business page; session refresh belongs to the HTTP layer. */
async function handleReload() {
  const address = route.fullPath
  try {
    await ElMessageBox.confirm(
      '重新加载后，当前页面尚未保存的内容将丢失。是否继续？',
      '刷新当前页面',
      { confirmButtonText: '重新加载', cancelButtonText: '保留当前页面', type: 'warning' }
    )
    if (route.fullPath === address) {
      invalidateOptions()
      tabstore.bumpViewKey()
    }
  } catch {
    /* Cancellation keeps the current page intact. */
  }
}

/** 处理下拉菜单命令 */
function handleCommand(command: string) {
  if (command === 'logout') {
    handleLogout()
  }
}

/** 退出登录 */
async function handleLogout() {
  try {
    // 调用 store 的退出登录方法（会自动调用后端接口）
    if (!await ustore.resetSaveData()) return
    // 跳转到登录页
    await router.replace({ name: 'Login' })
    ElMessage({
      type: 'success',
      message: '退出登录成功!'
    })
  } catch (err) {
    // 即使后端接口失败，也继续清理前端数据并跳转
    if (ustore.getToken) return
    await router.replace({ name: 'Login' })
    ElMessage({
      type: 'warning',
      message: '退出登录时出现异常，但已清理本地数据'
    })
  }
}
</script>

<style>
:root {
  --home-header-height: 64px;
  --home-menu-width: 232px;
}
@media (max-width: 1240px) {
  :root {
    --home-menu-width: 214px;
  }
}
@media (max-width: 720px) {
  :root {
    --home-header-height: 56px;
  }
}
</style>

<style scoped>
.header-row,
.header-title,
.header-nav,
.user-dropdown,
.location,
.menu-item-content,
.menu-item-left,
.sub-menu-title-left,
.sub-menu-title {
  display: flex;
  align-items: center;
}
.header-row {
  height: var(--home-header-height);
  background: white;
  position: relative;
  z-index: 10;
}
.header-title {
  flex: none;
  width: var(--home-menu-width);
  height: 100%;
  padding: 0 18px;
  gap: 10px;
  background: var(--psi-sidebar);
  color: white;
}
.app-icon {
  width: 32px;
  flex: none;
}
.app-name {
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
  font-size: 15px;
  color: white;
  font-weight: 600;
  white-space: nowrap;
}
.collapse-btn {
  font-size: 20px;
  color: #546a74;
  padding: 6px;
  border-radius: 7px;
}
.header-title.is-collapsed {
  width: 66px;
  padding: 0;
  justify-content: center;
}
.header-title .collapse-btn {
  color: #c7d9df;
}
.header-nav {
  height: 100%;
  flex: 1;
  min-width: 0;
  gap: 16px;
  padding: 0 var(--psi-gutter);
  border-bottom: 1px solid var(--psi-border);
}
.location {
  font-size: 14px;
  gap: 12px;
  color: #71838b;
  overflow: hidden;
  white-space: nowrap;
}
.location strong {
  color: var(--psi-ink);
  font-weight: 600;
  text-overflow: ellipsis;
  overflow: hidden;
}
.location .el-icon {
  color: #9cabb0;
  font-size: 12px;
}
.header-nav :deep(.navigation-search) {
  margin-left: auto;
}
.nav-btn {
  padding: 8px;
  color: #54717a;
}
.nav-btn:hover,
.header-nav .collapse-btn:hover {
  color: var(--psi-accent);
  background: #eff6f5;
}
.user-dropdown {
  border-left: 1px solid var(--psi-border);
  padding-left: 19px;
  gap: 9px;
  cursor: pointer;
  color: var(--psi-ink);
}
.user-dropdown .el-avatar {
  background: #d8f1eb;
  color: var(--psi-accent);
  font-weight: 650;
}
.user-name {
  max-width: 120px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 14px;
  font-weight: 550;
}
.user-dropdown .el-icon {
  margin: 0;
  color: #7a8d97;
}
.content-row {
  height: calc(100dvh - var(--home-header-height));
  display: flex;
  overflow: hidden;
}
.sidebar-menu {
  flex: none;
  width: var(--home-menu-width);
  height: 100%;
  overflow: auto;
  border: 0;
  padding: 16px 12px;
  scrollbar-width: thin;
  scrollbar-color: #37515a transparent;
}
.sidebar-menu::before {
  display: block;
  border-top: 1px solid #ffffff16;
  width: 100%;
  margin: -16px 0 18px;
}
.sidebar-menu.el-menu--collapse {
  width: 66px;
  padding-inline: 5px;
}
.sidebar-menu :deep(.el-menu-item),
.sidebar-menu :deep(.el-sub-menu__title) {
  height: 44px;
  line-height: 44px;
  margin: 4px 0;
  border-radius: 8px;
  font-size: 14px;
}
.sidebar-menu :deep(.el-menu-item .el-icon),
.sidebar-menu :deep(.el-sub-menu__title .el-icon:not(.el-sub-menu__icon-arrow)) {
  font-size: 18px;
  color: inherit;
  margin-right: 10px;
}
.sidebar-menu :deep(.el-sub-menu__icon-arrow) {
  font-size: 12px;
  right: 16px;
}
.sidebar-menu :deep(.el-sub-menu.is-opened > .el-sub-menu__title) {
  color: white;
}
.sidebar-menu :deep(.el-sub-menu__title:hover),
.sidebar-menu :deep(.el-menu-item:not(.is-active):hover) {
  background: #ffffff0e !important;
  color: white;
}
.sidebar-menu :deep(.el-menu-item.is-active) {
  background: #087f75 !important;
  box-shadow: 0 3px 8px #061e2214;
}
.sidebar-menu :deep(.el-menu-item-group__title) {
  padding: 0;
}
.sidebar-menu :deep(.el-sub-menu .el-menu) {
  background: transparent;
}
.sidebar-menu :deep(.el-sub-menu .el-menu-item) {
  min-width: 0;
  font-size: 13px;
  height: 39px;
  line-height: 39px;
  padding-right: 4px;
}
.sidebar-menu :deep(.el-sub-menu .el-menu-item .el-icon) {
  font-size: 16px;
}
.sidebar-menu :deep(.el-sub-menu .el-sub-menu__title) {
  font-size: 13px;
}
.menu-item-with-report,
.menu-item-centered {
  padding: 0 !important;
}
.menu-item-content {
  justify-content: space-between;
  width: 100%;
  padding-left: 34px;
  padding-right: 10px;
  min-width: 0;
}
.menu-item-left,
.sub-menu-title-left {
  min-width: 0;
  flex: 1;
}
.trade-purpose { flex: none; margin-left: 7px; font-size: 12px; opacity: .8; }
.menu-item-left > span,
.sub-menu-title-left > span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.report-btn,
.sub-menu-report-btn {
  font-size: 12px;
  padding: 0 7px;
  height: 27px;
  margin-left: 4px;
  font-weight: 600;
  color: #d4fbf4 !important;
  background: #23525b !important;
  border-radius: 5px;
}
.el-menu-item.is-active .report-btn {
  color: white !important;
  background: #ffffff21 !important;
}
.report-btn:hover,
.sub-menu-report-btn:hover {
  color: white !important;
  background: #ffffff36 !important;
}
.sub-menu-title {
  justify-content: space-between;
  width: 100%;
  padding-right: 5px;
  min-width: 0;
}
.main {
  position: relative;
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--psi-canvas);
  height: 100%;
  overflow: hidden;
}
.main > .el-tabs {
  flex: none;
  border: 0;
  box-shadow: none;
  background: white;
}
.main > .el-tabs :deep(> .el-tabs__content) {
  display: none;
}
.main > .el-tabs :deep(> .el-tabs__header) {
  padding: 0 14px;
  background: white;
  margin: 0;
  border-color: var(--psi-border);
}
.main > .el-tabs :deep(.el-tabs__item) {
  height: 41px;
  padding: 0 15px !important;
  font-size: 13px;
  border: 0 !important;
  color: #627781;
  margin: 0 !important;
  background: white;
}
.main > .el-tabs :deep(.el-tabs__item.is-active) {
  color: var(--psi-accent);
  background: #f0f9f7;
  box-shadow: inset 0 -2px var(--psi-accent);
  font-weight: 600;
}
.main > .el-tabs :deep(.el-tabs__item:not(.is-active):hover) {
  background: #f8fafb;
  color: var(--psi-ink);
}
.main > .el-tabs :deep(#tab-tab-operation) {
  padding: 0 !important;
}
.main > .el-tabs :deep(.is-icon-close) {
  margin-left: 9px;
  opacity: 0.78;
}
.main > .el-tabs :deep(.is-icon-close:hover) {
  color: white;
  background: var(--psi-accent);
}
.operation-icon {
  padding: 8px 15px;
  color: #81919b;
}
.navigation-progress {
  position: absolute;
  inset: 0 0 auto;
  height: 2px;
  z-index: 5;
  pointer-events: none;
  background: linear-gradient(90deg, transparent, #13ac94, transparent) no-repeat;
  background-size: 45% 100%;
  opacity: 0;
  animation: navigation-progress 1.2s ease-in-out 0.12s infinite;
}
@keyframes navigation-progress {
  from {
    opacity: 1;
    background-position: -85% 0;
  }
  to {
    opacity: 1;
    background-position: 185% 0;
  }
}
@media (prefers-reduced-motion: reduce) {
  .navigation-progress {
    animation: none;
    opacity: 1;
    background: var(--psi-accent);
  }
}
.header-nav .back-home { display: none; }
@media (max-width: 1000px) {
  .header-nav .back-home {
    display: inline-flex;
    margin: 0;
    height: 40px;
    color: var(--psi-accent);
    font-weight: 600;
  }
  .header-nav {
    gap: 10px;
  }
  .user-name {
    max-width: 82px;
  }
  .location {
    display: none;
  }
}
@media (max-width: 720px) {
  .header-title {
    display: none;
  }
  .header-title.is-collapsed {
    display: flex;
    width: 54px;
  }
  .header-nav {
    gap: 6px;
    padding: 0 10px;
  }
  .header-nav :deep(.navigation-search) {
    flex: 1;
    max-width: none;
    min-width: 0;
  }
  .user-name,
  .user-dropdown > .el-icon {
    display: none;
  }
  .user-dropdown {
    border: 0;
    padding-left: 0;
  }
  .sidebar-menu.el-menu--collapse {
    display: none;
  }
  .sidebar-menu:not(.el-menu--collapse) {
    position: absolute;
    z-index: 20;
    height: calc(100dvh - var(--home-header-height));
    box-shadow: 8px 0 24px #15243b26;
    width: 230px;
  }
  .main > .el-tabs :deep(> .el-tabs__header) {
    padding-inline: 5px;
  }
}
.sidebar-menu > .el-sub-menu:not(.settings-group) + .settings-group {
  border-top: 1px solid #ffffff24;
  margin-top: 12px;
  padding-top: 12px;
}
</style>
