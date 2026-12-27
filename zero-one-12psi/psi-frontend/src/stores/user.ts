import { defineStore } from 'pinia'
import type { Menu, MenuTreeVO, Oauth2TokenDTO, UserInfo } from '@/apis/login/type'
import { DataUpType, useHttp } from '@/plugins/http'
import { logout } from '@/apis/login'
import { ElMessage } from 'element-plus'
import { useRouterIcons } from '@/stores/router-icons'

import { invalidateOptions } from '@/apis/optionCache'

const initializations = new WeakMap<object, { version: number; pending: Promise<void> }>()
// A new login changes this marker. Renewing either credential keeps it.
import { clearEntryDrafts } from '@/composables/useEntryDraft'

const loginKey = 'psi.loginInstance'

export const useUserStore = defineStore('user', {
  state: () => ({
    sessionVersion: 0,
    loginInstance: null as string | null,
    sessionEnded: false,
    // 记录token
    token: null as string | null,
    // 记录refreshToken
    refreshToken: null as string | null,
    // 保存一个标识信息，指示登陆后需要加载的初始化数据是否完成
    loaded: false,
    // 保存当前用户
    user: null as UserInfo | null,
    // 菜单数据 - 从后端动态加载
    menus: [] as Array<Menu>
  }),
  getters: {
    // 获取token
    getToken: (state) => state.sessionEnded ? null : state.token || localStorage.getItem('token'),
    // 是否已加载
    isLoaded: (state) => state.loaded,
    // 获取当前用户
    getUser: (state) => state.user,
    followupOnly: (state) => state.user?.roles?.includes('ROLE_PSI_FOLLOWUP') === true,
    // 获取菜单
    getMenus: (state) => state.menus
  },
  actions: {
    // Fast navigations share one bootstrap per login. A stale response cannot install another user's menus.
    async ensureSession() {
      if (this.sessionEnded) throw new Error('登录状态已变化')
      if (this.loaded) return
      this.loadToken()
      this.loadRefreshToken()
      const version = this.sessionVersion
      const active = initializations.get(this)
      if (active?.version === version) return active.pending
      const pending = (async () => {
        await this.loadUser()
        if (this.sessionVersion !== version || !this.getToken) throw new Error('登录状态已变化')
        await this.loadMenus()
        if (this.sessionVersion !== version || !this.getToken) throw new Error('登录状态已变化')
        this.loaded = true
      })()
      initializations.set(this, { version, pending })
      try {
        await pending
      } finally {
        if (initializations.get(this)?.pending === pending) initializations.delete(this)
      }
    },
    async loadUser() {
      const version = this.sessionVersion
      const result = await useHttp().get<UserInfo>('/login/current-user', { _t: Date.now() },
        { headers: { 'Cache-Control': 'no-cache' } })
      if (version !== this.sessionVersion) throw new Error('登录状态已变化')
      if (result.code !== 10000 || !result.data?.id) throw new Error('未取得登录用户信息，请重新登录')
      this.user = result.data
    },
    async loadMenus() {
      const version = this.sessionVersion
      this.menus = []
      if (this.followupOnly) return
      try {
        const result = await useHttp().get<MenuTreeVO[]>('/login/get-menus', { _t: Date.now() },
          { headers: { 'Cache-Control': 'no-cache' } })
        if (version !== this.sessionVersion) throw new Error('登录状态已变化')
        if (result.code !== 10000 || !Array.isArray(result.data)) throw new Error('无法核实菜单权限')
        const menus = this.transformMenuTree(result.data)
        const home = menus.findIndex(menu =>
          menu.href === '/dashboard' || ['首页', 'Home', 'home'].includes(menu.text || ''))
        if (home >= 0) menus.splice(home, 1, ...(menus[home].children || []))
        this.menus = menus
      } catch (error) {
        if (version === this.sessionVersion && this.getToken) ElMessage.error('加载菜单失败，请稍后重试')
        throw error
      }
    },
    // 菜单名称到路径的映射表（使用现有的前端路由）
    getMenuPathMap(): Record<string, string> {
      return {
        // 暂时未实现的功能，映射到404页面或最接近的现有路由
        数据备份: '/system/backup',
        数据核准: '/system/summary',
        表单字段: '/sysmanage/menu', // 映射到菜单管理
        序列查询: '/serial-query',
        test2: '/dashboard', // 映射到首页
        // 首页
        首页: '/dashboard'
      }
    },
    /** 后端历史菜单路径纠正（即使后端带了 href 也要改） */
    getMenuHrefRewriteMap(): Record<string, string> {
      return {
        '/room/serial': '/serial-query',
        '/room/batch': '/batch-query',
        '/room/stock': '/inventory-query'
      }
    },
    // 将后端菜单树转换为前端菜单格式
    transformMenuTree(menuTree: Array<MenuTreeVO>): Array<Menu> {
      return menuTree.map((item) => {
        // 优先使用后端提供的路径（检查多个可能的字段名）
        let href =
          item.href ||
          item.resource ||
          (item as any).path ||
          (item as any).url ||
          (item as any).route ||
          (item as any).link ||
          undefined

        if (item.name === '数据备份' && (!href || href === '/system-settings')) href = '/system/backup'

        // 纠正后端历史错误路径（否则会直接进前端 404）
        if (href) {
          const rewrite = this.getMenuHrefRewriteMap()[href]
          if (rewrite) {
            href = rewrite
          }
        }

        // 分组占位菜单（#group）不是可跳转路由
        if (href && (href === '#group' || href.startsWith('#'))) {
          href = undefined
        }

        // 如果后端没有提供路径，尝试从映射表中查找
        if (!href && item.name) {
          const pathMap = this.getMenuPathMap()
          href = pathMap[item.name]
        }

        // 处理 hasReport 字段（可能是字符串 "true"/"false" 或布尔值）
        let hasReport = false
        if (item.hasReport !== undefined && item.hasReport !== null) {
          if (typeof item.hasReport === 'string') {
            hasReport = item.hasReport === 'true' || item.hasReport === '1'
          } else {
            hasReport = Boolean(item.hasReport)
          }
        }

        // 获取报表路径（优先使用 reportHref，如果没有则使用 href + '-report'）
        const reportHref = item.reportHref || undefined

        // 如果后端没有提供图标，则尝试从路由配置中获取
        const frontendIcon = href ? useRouterIcons().getIconByPath(href) : ''

        const menu: Menu = {
          id: String(item.id),
          text: item.name || '',
          icon: item.icon || frontendIcon || 'mdi:menu', // 优先使用后端图标，其次使用路由图标，最后使用默认图标
          href: href,
          pid: item.pid ? String(item.pid) : undefined,
          hideReport: item.hideReport || false,
          hasReport: hasReport,
          reportHref: reportHref
        }

        // 递归转换子菜单（即使 children 是空数组也要处理，确保结构完整）
        if (item.children && Array.isArray(item.children)) {
          if (item.children.length > 0) {
            menu.children = this.transformMenuTree(item.children)
          }
          // 注意：如果 children 是空数组，不设置 menu.children，表示这是叶子节点
        }

        return menu
      })
    },
    // 加载刷新凭证
    loadRefreshToken() {
      if (!this.sessionEnded && !this.refreshToken) this.refreshToken = localStorage.getItem('refreshToken')
    },
    // 加载token
    loadToken() {
      if (!this.sessionEnded && !this.token) {
        this.token = localStorage.getItem('token')
        this.loginInstance = localStorage.getItem(loginKey)
      }
    },
    // Never replace the author of an open draft with a different tab's login.
    syncSharedSession() {
      if (!this.token || this.sessionEnded) return false
      const instance = localStorage.getItem(loginKey)
      const token = localStorage.getItem('token')
      if (!token || instance !== this.loginInstance || (!instance && token !== this.token)) {
        this.clearSession(false)
        return true
      }
      if (token !== this.token) {
        this.token = token
        invalidateOptions()
      }
      this.refreshToken = localStorage.getItem('refreshToken')
      return false
    },
    // 刷新token
    async reloadToken() {
      // 先加载token和刷新凭证
      this.loadToken()
      this.loadRefreshToken()

      // 验证token和refreshToken是否存在
      if (!this.token || !this.refreshToken) {
        throw new Error('Token或RefreshToken不存在，请重新登录')
      }

      // 验证token格式（JWT应该包含两个点分隔符）
      if (this.token.split('.').length !== 3) {
        throw new Error('Token格式不正确，请重新登录')
      }

      if (this.refreshToken.split('.').length !== 3) {
        throw new Error('RefreshToken格式不正确，请重新登录')
      }

      const version = this.sessionVersion
      const original = this.token
      // 发送刷新凭证请求
      const data = await useHttp().post<Oauth2TokenDTO>(
        '/login/refresh-token',
        {
          refreshToken: this.refreshToken,
          token: this.token
        },
        {
          upType: DataUpType.form
        }
      )
      //设置Token相关属性
      if (this.sessionVersion !== version) throw new Error('登录状态已变化')
      if (this.token !== original) return
      if (!data.data?.token) throw new Error('登录凭证未续期')
      this.setToken(data.data, true)
    },
    // 设置是否加载完成
    setLoaded(loaded: boolean) {
      this.loaded = loaded
    },
    // 设置token
    setToken(data: Oauth2TokenDTO, renewing = false) {
      if (!renewing) {
        clearEntryDrafts(localStorage.getItem(loginKey))
        this.sessionVersion++
        this.sessionEnded = false
        this.loginInstance = crypto.randomUUID?.() || Date.now() + '-' + Math.random()
        localStorage.setItem(loginKey, this.loginInstance)
        this.user = null
        this.menus = []
        this.loaded = false
        sessionStorage.removeItem('psi.tradeFrame')
        sessionStorage.removeItem('psi.tradeActor')
      }
      invalidateOptions()
      this.token = data.token
      this.refreshToken = data.refreshToken || (renewing ? this.refreshToken : null)
      if (this.token) localStorage.setItem('token', this.token)
      if (this.refreshToken) localStorage.setItem('refreshToken', this.refreshToken)
      else localStorage.removeItem('refreshToken')
    },
    // 本地凭证失效时立即清理，不依赖退出接口成功。
    clearSession(clearShared = true) {
      clearEntryDrafts(this.loginInstance)
      const ownsCredentials = this.loginInstance === localStorage.getItem(loginKey)
      this.sessionVersion++
      this.sessionEnded = true
      this.loginInstance = null
      invalidateOptions()
      sessionStorage.removeItem('psi.tradeFrame')
      sessionStorage.removeItem('psi.tradeActor')
      this.loaded = false
      this.user = null
      this.menus = []
      this.token = null
      this.refreshToken = null
      if (clearShared && ownsCredentials) {
        localStorage.removeItem('token')
        localStorage.removeItem('refreshToken')
        localStorage.removeItem(loginKey)
      }
    },
    // 重置数据（退出登录）
    async resetSaveData() {
      const version = this.sessionVersion
      // 先调用后端退出登录接口
      try {
        await logout()
      } catch (err) {
        // 退出登录接口调用失败不影响前端清理数据
        if (import.meta.env.DEV) {
          console.warn('[退出登录] 后端接口调用失败，但继续清理前端数据:', err)
        }
      }
      // 清理前端数据
      if (version !== this.sessionVersion) return false
      this.clearSession()
      return true
    }
  }
})
