import { it, expect, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createPinia } from 'pinia'
import DocumentForm from './DocumentForm.vue'

vi.mock('@/components/lib/Logistics.vue', () => ({default:{template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/PeopleList.vue', () => ({default:{template:'<div />'}}))
vi.mock('@/components/goodSearchConpoent/Account.vue', () => ({default:{template:'<div />'}}))

it.each(['receivedAmount','paidAmount'])('validates %s and document costs when a settlement limit is supplied', async field => {
  const wrapper = mount(DocumentForm, {
    props:{fields:[field,'documentFee'],optionalFields:[field,'documentFee'],settlementLimit:15.5},
    global:{plugins:[createPinia(), ElementPlus]}
  })
  try {
    await flushPromises()
    const form = wrapper.vm.formRef!
    const check = () => form.validate().catch(() => false)
    expect(await check()).toBe(true)
    wrapper.vm.formdata[field] = 'abc'
    expect(await check()).toBe(false)
    wrapper.vm.formdata[field] = '15.5001'
    expect(await check()).toBe(false)
    await vi.waitFor(() => expect(wrapper.text()).toContain('不能超过'))
    wrapper.vm.formdata[field] = '15.5000'
    expect(await check()).toBe(true)
    wrapper.vm.formdata.documentFee = -1
    expect(await check()).toBe(false)
    wrapper.vm.formdata.documentFee = 0.00001
    expect(await check()).toBe(false)
    wrapper.vm.formdata.documentFee = 0
    expect(await check()).toBe(true)
  } finally { wrapper.unmount() }
})
