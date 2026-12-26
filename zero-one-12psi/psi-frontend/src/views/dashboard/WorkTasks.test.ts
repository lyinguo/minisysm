import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { tabMemory } from '@/composables/useTabMemory'
import WorkTasks from './WorkTasks.vue'

const { get, route } = vi.hoisted(() => ({
  get: vi.fn(),
  route: { path: '/work-tasks', fullPath: '/work-tasks', query: {} }
}))
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ push: vi.fn() }) }))
vi.mock('@/plugins/http', () => ({ useHttp: () => ({ get }) }))

const render = (tabs: Map<string, object>) => mount(WorkTasks, {
  global: { plugins: [ElementPlus], provide: { [tabMemory]: tabs } }
})
const empty = { code: 10000, data: { rows: [], total: 0, admin: false } }

describe('任务表按标签恢复筛选', () => {
  beforeEach(() => {
    vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
    route.fullPath = route.path
    route.query = {}
    get.mockReset().mockResolvedValue(empty)
  })
  afterEach(() => { vi.unstubAllGlobals() })
  it('切回时保留未提交关键词和页码，以已生效条件重新读任务', async () => {
    const tabs = new Map<string, object>()
    get.mockResolvedValue({ code: 10000, data: { rows: [], total: 70, admin: false } })
    const first = render(tabs)
    try {
      await flushPromises()
      const box = first.get('input[placeholder="搜索名称或编号"]')
      await box.setValue('CGDD01')
      await box.trigger('keyup.enter')
      await flushPromises()
      await first.get('.el-pagination .btn-next').trigger('click')
      await flushPromises()
      await box.setValue('草稿内容')
    } finally { first.unmount() }
    get.mockClear()
    const back = render(tabs)
    try {
      await flushPromises()
      expect(get).toHaveBeenCalledTimes(1)
      expect(get).toHaveBeenCalledWith('/basic_information/tasks', expect.objectContaining({
        keyword: 'CGDD01', page: 2
      }))
      expect(back.get<HTMLInputElement>('input[placeholder="搜索名称或编号"]').element.value).toBe('草稿内容')
    } finally { back.unmount() }
  })

  it('按链接定位时忽略手动筛选，失败重试仍带原条件', async () => {
    const tabs = new Map<string, object>()
    route.fullPath = '/work-tasks?state=open&kind=swap&keyword=WH'
    route.query = { state: 'open', kind: 'swap', keyword: 'WH' }
    get.mockRejectedValueOnce(new Error('网络中断'))
    const wrapper = render(tabs)
    try {
      await flushPromises()
      const retry = wrapper.findAll('button').find(button => button.text() === '重新加载')
      await retry!.trigger('click')
      await flushPromises()
      expect(tabs.size).toBe(0)
      expect(get).toHaveBeenCalledTimes(2)
      expect(get).toHaveBeenLastCalledWith('/basic_information/tasks', expect.objectContaining(route.query))
      expect(wrapper.text()).not.toContain('任务加载失败')
    } finally { wrapper.unmount() }
  })
})
