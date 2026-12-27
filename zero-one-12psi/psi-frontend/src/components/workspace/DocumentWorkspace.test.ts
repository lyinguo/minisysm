import { defineComponent, h, ref } from 'vue'
import { createMemoryHistory, createRouter, onBeforeRouteLeave, RouterView, useRoute, useRouter } from 'vue-router'
import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import ElementPlus from 'element-plus'
import DocumentWorkspace from './DocumentWorkspace.vue'
import { useDocumentNavigation } from '@/composables/useDocumentNavigation'

vi.mock('@/stores/user', () => ({ useUserStore: () => ({ getToken: 'test', followupOnly: false }) }))

async function setup(navigate = true) {
  const resume = vi.fn()
  const refresh = vi.fn()
  const locked = ref(false)
  const root = defineComponent({
    setup() {
      const open = useDocumentNavigation()
      const value = ref('保留的筛选条件')
      return () => h('button', { class: 'order', onClick: () => open('/sales-order-report?sale=23&number=S23&resumeReturn=1', resume) }, value.value)
    }
  })
  const sale = defineComponent({
    setup() {
      const open = useDocumentNavigation()
      const route = useRoute()
      const router = useRouter()
      return () => [
        h('button', { class: 'receipt', onClick: () => open('/receipt-order?sale=23', refresh) }, String(route.query.sale)),
        h('button', { class: 'close-sale', onClick: () => router.replace({query: {number: 'S23', resumeReturn: '1'}}) }, '返回')
      ]
    }
  })
  const receipt = defineComponent({
    setup() {
      const nav = useDocumentNavigation()
      const route = useRoute()
      const router = useRouter()
      onBeforeRouteLeave(() => !locked.value)
      return () => [
        h('button', { class: 'save', onClick: () => router.replace({query: {receipt:'37'}}) }, route.fullPath),
        h('button', { class: 'back', onClick: () => nav.back() }, nav.parentPath)
      ]
    }
  })
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/dashboard', component: root },
    { path: '/sales-order-report', component: () => Promise.resolve(sale) },
    { path: '/receipt-order', component: receipt },
    { path: '/inventory-query', component: {render: () => h('span', '库存')} }
  ] })
  await router.push('/dashboard?filter=pending')
  const wrapper = mount(defineComponent({
    template: '<RouterView v-slot="{Component}"><DocumentWorkspace><component :is="Component"/></DocumentWorkspace></RouterView>',
    components: { DocumentWorkspace, RouterView }
  }), { global: {plugins: [router, ElementPlus]} })
  async function click(selector: string) {
    await wrapper.get(selector).trigger('click')
    await flushPromises()
  }
  if (navigate) {
    await click('.order')
    await click('.receipt')
  }
  return { wrapper, router, locked, resume, refresh, click }
}

describe('单据工作区', () => {
  it('保存下游单据只更新该单，逐层返回时各刷新一次', async () => {
    const { wrapper, router, resume, refresh, click } = await setup()
    expect(wrapper.get('.back').text()).toBe('/sales-order-report')
    expect(wrapper.get('.save').text()).toBe('/receipt-order?sale=23')
    await click('.save')
    expect(wrapper.get('.save').text()).toBe('/receipt-order?receipt=37')
    await click('.back')
    expect(wrapper.get('.receipt').text()).toBe('23')
    expect(refresh).toHaveBeenCalledTimes(1)
    expect(resume).not.toHaveBeenCalled()
    await click('.close-sale')
    expect(resume).toHaveBeenCalledTimes(1)
    expect(wrapper.get('.order').text()).toBe('保留的筛选条件')
    expect(wrapper.find('.linked-document').exists()).toBe(false)
    expect(router.currentRoute.value.fullPath).toBe('/dashboard?filter=pending')
    wrapper.unmount()
  })

  it('跨级返回也遵守未保存确认', async () => {
    const { wrapper, locked, click, resume } = await setup()
    locked.value = true
    await click('.linked-document .linked-document .doc-path button')
    expect(wrapper.find('.save').exists()).toBe(true)
    locked.value = false
    await click('.linked-document .linked-document .doc-path button')
    expect(wrapper.find('.linked-document').exists()).toBe(false)
    expect(resume).toHaveBeenCalledOnce()
    wrapper.unmount()
  })

  it('刷新只提示继续查看已保存单据，忽略无关参数，关闭后不再提示', async () => {
    localStorage.setItem('psi.loginInstance', 'test-login')
    try {
      const first = await setup()
      await first.click('.save')
      first.wrapper.unmount()
      const second = await setup(false)
      expect(second.wrapper.find('.save').exists()).toBe(false)
      await second.click('.resume-link button')
      expect(second.wrapper.get('.save').text()).toBe('/receipt-order?receipt=37')
      await second.click('.back')
      second.wrapper.unmount()
      const again = await setup(false)
      expect(again.wrapper.find('.resume-link').exists()).toBe(false)
      again.wrapper.unmount()
    } finally {
      localStorage.removeItem('psi.loginInstance')
      sessionStorage.clear()
    }
  })

  it('未保存时可以取消返回或切换菜单，确认后才能离开', async () => {
    const { wrapper, router, locked, refresh, click } = await setup()
    locked.value = true
    await click('.back')
    await router.push('/inventory-query')
    expect(router.currentRoute.value.path).toBe('/dashboard')
    expect(wrapper.find('.save').exists()).toBe(true)
    expect(refresh).not.toHaveBeenCalled()
    locked.value = false
    await router.push('/inventory-query')
    await flushPromises()
    expect(wrapper.text()).toContain('库存')
    expect(wrapper.find('.linked-document').exists()).toBe(false)
    wrapper.unmount()
  })
})
