import { afterEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, ref } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, RouterView, onBeforeRouteLeave } from 'vue-router'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import HomeView from './HomeView.vue'
import { useTabStore } from '@/stores/tab'
import { useUserStore } from '@/stores/user'
import { usePurchaseStore, useSalesStore } from '@/stores/purchase'
import { useTabMemory } from '@/composables/useTabMemory'
import { usePageRevisit } from '@/composables/usePageRevisit'
import { resetWorkspace } from '@/stores/resetWorkspace'

vi.mock('@/components/ReIcon/src/hooks', () => ({ useRenderIcon: () => 'span' }))

let dispose: (() => void) | undefined
afterEach(() => {
  dispose?.()
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
})

async function workspace() {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
  const pinia = createPinia()
  const tabs = useTabStore(pinia)
  const paths = ['/serial-query', '/inventory-query', '/payment-order', '/purchase-order-report',
    '/sales-order-report', '/sales-booking-report', '/sales-booking', '/customer-manage', '/product-manage',
    '/warehouse-manage', '/supplier-manage', '/batch-query', '/sales-return']
  const menus = paths.map(href => ({ id: href, text: href, href, icon: '' }))
  useUserStore(pinia).menus = [{ id: 'root', text: '业务', children: menus, icon: '' }]
  const revisited = vi.fn()
  const page = defineComponent({
    setup() {
      const value = router.currentRoute.value.path === '/sales-return'
        ? useTabMemory(() => ref(''))
        : ref('')
      usePageRevisit(revisited)
      return () => h('input', {
        value: value.value,
        onInput: (event: Event) => { value.value = (event.target as HTMLInputElement).value }
      })
    }
  })
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{
      path: '/', component: HomeView,
      children: ['/dashboard', ...paths].map(path => ({ path, component: page, meta: { label: path } }))
    }]
  })
  await router.push(paths[0])
  const wrapper = mount(RouterView, {
    attachTo: document.body, global: { plugins: [pinia, router, ElementPlus] }
  })
  dispose = () => wrapper.unmount()
  await flushPromises()
  const field = () => wrapper.get<HTMLInputElement>('.routerPage input')
  const select = (path: string) => wrapper.findAll('.sidebar-menu .el-menu-item')
    .find(item => item.text() === path)!.trigger('click')
  const tab = (path: string) => wrapper.get(`[id="tab-${path}"]`)
  return { router, tabs, field, tab, select, revisited, wrapper }
}

describe('工作台连续导航', () => {
  it('removes a busy editor before redirecting an expired session, while retaining its normal leave guard', async () => {
    const pinia = createPinia()
    const user = useUserStore(pinia)
    user.setToken({ token:'test.session.token', tokenHead:'Bearer', refreshToken:'test.refresh.token' })
    const guarded = defineComponent({
      setup() { onBeforeRouteLeave(() => false); return () => h('div', '受保护的输入') }
    })
    const router = createRouter({ history: createMemoryHistory(), routes:[
      {path:'/', component:HomeView, children:[{path:'receipt-order', component:guarded}]},
      {path:'/login', name:'Login', component:{template:'<div>登录</div>'}}
    ]})
    await router.push('/receipt-order')
    const wrapper = mount(RouterView, {global:{plugins:[pinia, router, ElementPlus]}})
    dispose = () => wrapper.unmount()
    await flushPromises()
    await router.replace('/login')
    expect(router.currentRoute.value.path).toBe('/receipt-order')
    expect(wrapper.text()).toContain('受保护的输入')
    user.clearSession()
    await flushPromises()
    expect(wrapper.text()).not.toContain('受保护的输入')
    await router.replace('/login')
    expect(router.currentRoute.value.path).toBe('/login')
  })
  it('慢页面未加载完又点回原页面时，保留原输入且不产生多余标签', async () => {
    const { router, tabs, field, select, tab } = await workspace()
    let release!: () => void
    const pause = new Promise<void>(resolve => { release = resolve })
    router.beforeResolve(to => to.path === '/inventory-query' ? pause : true)
    await field().setValue('SERIAL')
    await select('/inventory-query')
    await flushPromises()
    expect(field().element.value).toBe('SERIAL')
    await select('/serial-query')
    release()
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/serial-query')
    expect(tab('/serial-query').classes()).toContain('is-active')
    expect(field().element.value).toBe('SERIAL')
    expect(tabs.tabs.map(item => item.path)).toEqual(['/serial-query'])
  })

  it('拒绝离开后，菜单、标签、关闭操作均不能丢掉当前页', async () => {
    const { router, tabs, field, tab, select, wrapper } = await workspace()
    await router.push('/payment-order')
    await field().setValue('pending')
    router.beforeEach(() => false)
    await select('/inventory-query')
    await flushPromises()
    await tab('/serial-query').trigger('click')
    await flushPromises()
    await tab('/payment-order').get('.is-icon-close').trigger('click')
    await flushPromises()
    expect(tabs.tabs.map(item => item.path)).toEqual(['/serial-query', '/payment-order'])
    expect(tab('/payment-order').classes()).toContain('is-active')
    expect(wrapper.get('.sidebar-menu .el-menu-item.is-active').text()).toBe('/payment-order')
    expect(field().element.value).toBe('pending')
  })

  it('恢复筛选时重查一次，刷新只影响当前页，关闭标签后丢弃缓存', async () => {
    const { router, tabs, field, tab, revisited } = await workspace()
    await field().setValue('SERIAL')
    await router.push('/inventory-query')
    await field().setValue('STOCK')
    tabs.bumpViewKey()
    await flushPromises()
    expect(field().element.value).toBe('')
    await tab('/serial-query').trigger('click')
    await flushPromises()
    expect(field().element.value).toBe('SERIAL')
    expect(revisited).toHaveBeenCalledTimes(1)
    await tab('/serial-query').get('.is-icon-close').trigger('click')
    await flushPromises()
    await router.push('/serial-query')
    expect(field().element.value).toBe('')
  })

  it('报表标签保留最后的定位参数，结算页不复用旧表单', async () => {
    const { router, field, tab } = await workspace()
    await router.push('/purchase-order-report?number=OLD')
    await router.replace('/purchase-order-report?number=NEW')
    await router.push('/payment-order')
    await field().setValue('private')
    await tab('/purchase-order-report').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/purchase-order-report?number=NEW')
    await router.push('/payment-order')
    expect(field().element.value).toBe('')
  })

  it('普通单据列表保留筛选，指定单据的跳转不使用旧列表', async () => {
    const { router, field, tab, revisited } = await workspace()
    await router.push('/sales-order-report')
    await field().setValue('SALE')
    await router.push('/purchase-order-report')
    await field().setValue('PURCHASE')
    await tab('/sales-order-report').trigger('click')
    await flushPromises()
    expect(field().element.value).toBe('SALE')
    expect(revisited).toHaveBeenCalledTimes(1)
    await router.push('/sales-order-report?sale=12')
    expect(field().element.value).toBe('')
    await router.push('/purchase-order-report')
    expect(field().element.value).toBe('PURCHASE')
  })

  it('列表缓存轮换不挤掉正在填写的录入页，超出标签上限淘汰最久未用的普通页', async () => {
    const { router, field, tabs } = await workspace()
    await router.push('/sales-booking')
    await field().setValue('DRAFT')
    for (const path of ['/inventory-query', '/sales-order-report', '/purchase-order-report',
      '/sales-booking-report', '/customer-manage', '/product-manage', '/warehouse-manage',
      '/supplier-manage', '/batch-query']) await router.push(path)
    await router.push('/sales-booking')
    expect(field().element.value).toBe('DRAFT')
    await router.push('/serial-query')
    for (let i = 0; i < 5; i++) tabs.syncRouteTab('/extra-' + i)
    expect(tabs.tabs).toHaveLength(15)
    expect(tabs.getTabIndex('/sales-booking')).toBeGreaterThanOrEqual(0)
    expect(tabs.getTabIndex('/serial-query')).toBeGreaterThanOrEqual(0)
    expect(tabs.getTabIndex('/inventory-query')).toBe(-1)
  })

  it('退货切换保留输入，更新定位地址保留滚动位置，刷新与关签清空输入', async () => {
    const { router, wrapper, field, tab, tabs } = await workspace()
    await router.push('/sales-return')
    await field().setValue('RETURN')
    const viewport = wrapper.get('.routerPage').element
    viewport.scrollTop = 160
    await router.replace('/sales-return?draft=42')
    await flushPromises()
    expect(viewport.scrollTop).toBe(160)
    await router.push('/inventory-query')
    await tab('/sales-return').trigger('click')
    await flushPromises()
    expect(field().element.value).toBe('RETURN')
    tabs.bumpViewKey()
    await flushPromises()
    expect(field().element.value).toBe('')
    await field().setValue('CLOSE')
    await tab('/sales-return').get('.is-icon-close').trigger('click')
    await flushPromises()
    await router.push('/sales-return')
    expect(field().element.value).toBe('')
  })

  it('销售和采购缓存独立，会话切换后清除草稿和标签', () => {
    const pinia = setActivePinia(createPinia())
    const sales = useSalesStore(pinia)
    const purchase = usePurchaseStore(pinia)
    sales.setItems([{ tpt: 100 }])
    expect(purchase.getItems).toEqual([])
    purchase.savePurchaseBookData({
      headerForm: { supplier: '', documentDate: '', documentNumber: 'TEST' },
      tableData: [], isAudited: false
    })
    expect(sales.getPurchaseBookData).toBeNull()
    useTabStore().syncRouteTab('/payment-order', '付款单', '/payment-order?payment=1')
    resetWorkspace()
    expect(purchase.getPurchaseBookData).toBeNull()
    expect(sales.getItems).toEqual([])
    expect(useTabStore().tabs).toEqual([])
  })
})
