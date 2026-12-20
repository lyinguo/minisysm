import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import router from '@/router'
import LoginView from '@/views/LoginView.vue'

describe('登录入口与路由', () => {
  it('登录表单保留账号密码和登录按钮，不提供演示链接', async () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    await router.push('/login')
    const wrapper = mount(LoginView, { global: { plugins: [pinia, router, ElementPlus] } })
    try {
      expect(wrapper.find('input[placeholder="请输入账号"]').exists()).toBe(true)
      expect(wrapper.find('input[type="password"]').exists()).toBe(true)
      expect(wrapper.get('button.login-button').text()).toMatch(/登\s*录/)
      expect(wrapper.text()).not.toContain('示例演示')
      expect(wrapper.find('a[href^="/sample"]').exists()).toBe(false)
    } finally {
      wrapper.unmount()
    }
  })

  it.each(['/sample', '/sample/file', '/sample/user'])('旧地址 %s 匹配未找到页面', (path) => {
    expect(router.resolve(path).name).toBe('NotFound')
  })

  it('未登录访问工作台仍跳转到登录页', async () => {
    setActivePinia(createPinia())
    await router.push('/dashboard')
    expect(router.currentRoute.value.name).toBe('Login')
  })
})
