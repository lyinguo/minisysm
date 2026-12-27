import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import ElementPlus from 'element-plus'
import routes from '@/router/main/sysparams'
import warehouseReports from '@/router/main/report'
import DataVerification from './DataVerification.vue'

const { get } = vi.hoisted(() => ({ get: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => ({ get }) }))

describe('legacy data verification menu', () => {
  it('resolves the real menu URL and navigates to an implemented reconciliation report', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [...routes, ...warehouseReports]
        .filter((route) => route.component)
        .map((route) => ({
          path: '/' + route.path,
          name: route.name,
          meta: route.meta,
          component:
            route.name === 'SystemSummary' ? DataVerification : { template: '<div>核对报表</div>' }
        }))
    })
    const resolved = router.resolve('/system/summary')
    expect(resolved.name).toBe('SystemSummary')
    expect(resolved.meta.label).toBe('数据核准')
    await router.push('/system/summary')
    get
      .mockResolvedValueOnce({
        code: 10000,
        data: {
          total: 1,
          rows: [{ subject: '库存', recordId: 'QA-TEST', label: '测试商品', reason: '仓库失联' }]
        }
      })
      .mockRejectedValueOnce(new Error('unavailable'))
    const wrapper = mount(DataVerification, { global: { plugins: [router, ElementPlus] } })
    try {
      await flushPromises()
      expect(get).toHaveBeenCalledWith('/homepage/system/reconciliation', {
        kind: 'stock',
        page: 1
      })
      expect(wrapper.text()).toContain('仓库失联')
      expect(wrapper.text()).toContain('不会改写')
      await wrapper
        .findAll('button')
        .find((b) => b.text() === '重新核对本项')!
        .trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('未完成核对')
      expect(wrapper.text()).not.toContain('仓库失联')
      get.mockImplementation(async (_path, query) => {
        if (query.kind === 'movements') throw new Error('temporary failure')
        return { code: 10000, data: { total: query.kind === 'settlements' ? 3 : 0, rows: [] } }
      })
      await wrapper.findAll('button').find(b => b.text() === '核对全部')!.trigger('click')
      await flushPromises()
      const checks = wrapper.findAll('.audit-summary button')
      expect(checks).toHaveLength(10)
      expect(checks[2].text()).toContain('未完成')
      expect(checks[3].text()).toContain('3')
      await checks[3].trigger('click')
      await flushPromises()
      expect(get).toHaveBeenLastCalledWith('/homepage/system/reconciliation', {kind: 'settlements', page: 1})
      expect(wrapper.text()).not.toContain('未完成核对')
      await wrapper
        .findAll('button')
        .find((button) => button.text() === '查看库存余额')!
        .trigger('click')
      await flushPromises()
      expect(router.currentRoute.value.name).toBe('InventorySummary')
    } finally {
      wrapper.unmount()
    }
  })
})
