import { defineStore } from 'pinia'
import type { TabRoute } from '@/types/Route'

//FIXME 如果主界面首页路径不是/dashboard则需要修改此变量的值
const INDEX_PATH = '/dashboard'

/** 最多同时打开的标签数，优先回收较久未使用的普通列表 */
export const MAX_TABS = 15

// 工作台内只为这些录入页保留独立的表单实例。
export const entryPages = new Set(['/purchase-booking', '/purchase-order', '/sales-booking', '/sales-order'])

// 销售退货保留输入，切回时重新核验数据，同样避免被普通列表挤掉。
export const salesReturnPages = new Set(['/sales-return', '/sales-return-report'])

export const useTabStore = defineStore('tab', {
  state: () => ({
    /**  已经打开的标签页 */
    tabs: [] as Array<TabRoute>,
    recent: [] as string[],
    /** 当前激活的标签页（与路由 path 对齐） */
    activeIndex: INDEX_PATH,
    /** 首页的标签路径 */
    indexPath: INDEX_PATH,
    /** 主内容区强制刷新计数，用于路由已变但组件未卸载时 */
    viewKey: 0
  }),
  getters: {
    /** 获取已经打开的标签页 */
    getTabs: (state) => state.tabs,
    /** 获取当前激活的标签页 */
    getActiveIndex: (state) => state.activeIndex,
    /** 获取指定标签页索引值 */
    getTabIndex: (state) => (path: string) => {
      return state.tabs.findIndex((item) => item.path === path)
    },
    /** el-tabs 可用的激活项：必须是已存在的 tab 或首页 */
    resolvedActiveTab: (state) => {
      if (state.activeIndex === state.indexPath) return state.indexPath
      if (state.tabs.some((t) => t.path === state.activeIndex)) return state.activeIndex
      return state.indexPath
    }
  },
  actions: {
    /** 添加标签页 */
    addTab(data: TabRoute) {
      if (data.path === this.indexPath) return
      if (this.getTabIndex(data.path) !== -1) return
      while (this.tabs.length >= MAX_TABS) {
        const oldest = this.recent.find(path => !entryPages.has(path) && !salesReturnPages.has(path) && this.getTabIndex(path) >= 0)
        this.remTab(oldest || this.tabs[0].path)
      }
      this.tabs.push(data)
    },
    /** 只同步已经生效的路由。切换标签不触发强制刷新。 */
    syncRouteTab(path: string, label?: string, fullPath = path) {
      if (!path) return
      this.activeIndex = path
      if (path === this.indexPath) return
      this.recent = [...this.recent.filter(item => item !== path), path]
      const tab = this.tabs.find(item => item.path === path)
      if (tab) {
        tab.fullPath = fullPath
        if (label) tab.label = label
        return
      }
      this.addTab({ path, fullPath, label: label || path })
    },
    bumpViewKey() {
      this.viewKey += 1
    },
    /** 删除标签页 */
    remTab(path: string) {
      const index = this.getTabIndex(path)
      if (index == -1) return
      this.tabs.splice(index, 1)
      this.recent = this.recent.filter(item => item !== path)
    },
    /** 删除指定标签页前面的标签页 */
    remBeforeTab(path: string) {
      if (path === this.indexPath) return
      const index = this.getTabIndex(path)
      if (index == -1) return
      this.tabs.splice(0, index)
      this.recent = this.recent.filter(item => this.getTabIndex(item) >= 0)
    },
    /** 删除指定标签页后面的标签页 */
    remAfterTab(path: string) {
      if (path === this.indexPath) {
        this.reset()
        return
      }
      const index = this.getTabIndex(path)
      if (index == -1) return
      this.tabs.splice(index + 1)
      this.recent = this.recent.filter(item => this.getTabIndex(item) >= 0)
    },
    /** 设置当前激活的标签页 */
    setActiveIndex(index: string) {
      this.activeIndex = index
    },
    /** 重置数据 */
    reset() {
      this.tabs = []
      this.recent = []
      this.activeIndex = INDEX_PATH
      this.bumpViewKey()
    }
  }
})
