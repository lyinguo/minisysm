import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ElementPlus, { ElMessageBox } from 'element-plus'
import SystemSettings from './SystemSettings.vue'
import { clearSettings, readSettings, workspaceSettings } from '@/composables/useBusinessSettings'

const http = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn() }))
vi.mock('@/plugins/http', () => ({ useHttp: () => http }))
vi.mock('@/stores/user', () => ({ useUserStore: () => ({ menus: [] }) }))
vi.mock('vue-router', () => ({ useRouter: () => ({}) }))

afterEach(() => {
  clearSettings()
  vi.clearAllMocks()
  vi.restoreAllMocks()
})

const rows = [
  { id: 'f', name: 'fun', info: '{"examine":true,"valuation":"ma"}' },
  { id: 'c', name: 'crCategory', info: '["零售"]', remark: '客户类别' }
]
async function open() {
  http.get.mockResolvedValue({ code: 10000, data: rows })
  vi.spyOn(ElMessageBox, 'confirm').mockResolvedValue('confirm' as Awaited<ReturnType<typeof ElMessageBox.confirm>>)
  const wrapper = mount(SystemSettings, { global: { plugins: [ElementPlus] } })
  await flushPromises()
  return wrapper
}

describe('business settings', () => {
  it('keeps rules read-only, sends only the changed entry and refreshes consumers after verification', async () => {
    const wrapper = await open()
    try {
      await wrapper.findAll('nav button:not(.el-button)')[7].trigger('click')
      expect(wrapper.text()).toContain('功能参数暂只读')
      expect(wrapper.find('.el-switch.is-disabled').exists()).toBe(true)
      expect(wrapper.find('footer').exists()).toBe(false)
      await wrapper.findAll('nav button:not(.el-button)')[0].trigger('click')
      expect(wrapper.text()).not.toContain('去客户管理')
      const update = { ...rows[1], info: '["零售","经销商"]' }
      http.put.mockImplementationOnce(async () => {
        http.get.mockResolvedValue({ code: 10000, data: [rows[0], update] })
        return { code: 10000 }
      })
      await wrapper.find('.entry input').setValue(' 经销商 ')
      await wrapper.find('footer .el-button--primary').trigger('click')
      await flushPromises()
      expect(http.put.mock.calls[0][1]).toEqual([update])
      expect(workspaceSettings.value.crCategory).toEqual(['零售', '经销商'])
      expect(wrapper.text()).toContain('已保存')
    } finally { wrapper.unmount() }
  })
  it('keeps edits local on duplicates and concurrent changes', async () => {
    const wrapper = await open()
    try {
      await wrapper.find('.entry input').setValue('零售')
      await wrapper.find('.entry button').trigger('click')
      expect(wrapper.findAll('.choice')).toHaveLength(1)
      await wrapper.find('.entry input').setValue('经销商')
      http.get.mockResolvedValueOnce({ code: 10000, data: [{ ...rows[1], info: '["其他"]' }] })
      await wrapper.find('footer .el-button--primary').trigger('click')
      await flushPromises()
      expect(wrapper.text()).toContain('已被别人修改')
      expect(wrapper.text()).toContain('经销商')
      expect(http.put).not.toHaveBeenCalled()
    } finally { wrapper.unmount() }
  })
  it('isolates missing, duplicate and malformed data from valid entries', () => {
    const data = readSettings([...rows, rows[0], { id: 'b', name: 'brand', info: 'invalid' }])
    expect(data.errors.fun).toBeTruthy()
    expect(data.errors.brand).toBeTruthy()
    expect(data.errors.unit).toBeTruthy()
    expect(data.fields.crCategory).toEqual(['零售'])
  })
})
