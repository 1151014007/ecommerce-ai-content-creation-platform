import { flushPromises, mount } from '@vue/test-utils'
import { describe, it, expect, vi } from 'vitest'
import LoginPage from './LoginPage.vue'

describe('login', () => {
  it('submits the account and opens the authenticated workspace', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({ id: 'u1', username: 'owner' }) }))
    const view = mount(LoginPage)
    await view.get('input[name=username]').setValue('owner')
    await view.get('input[name=password]').setValue('local-password')
    await view.get('form').trigger('submit')
    await flushPromises()
    expect(view.emitted('signed-in')[0][0].username).toBe('owner')
  })

  it('keeps the form and shows a useful authentication error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 401, json: async () => ({ code: 'invalid_credentials', message: '用户名或密码不正确' }) }))
    const view = mount(LoginPage)
    await view.get('input[name=username]').setValue('owner')
    await view.get('input[name=password]').setValue('wrong')
    await view.get('form').trigger('submit')
    await flushPromises()
    expect(view.get('[role=alert]').text()).toContain('用户名或密码不正确')
    expect(view.emitted('signed-in')).toBeUndefined()
    expect(view.get('button[type=submit]').attributes('disabled')).toBeUndefined()
  })
})
