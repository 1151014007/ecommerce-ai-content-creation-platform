import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import { it, expect, vi } from 'vitest'
import CreatePage from './CreatePage.vue'
vi.mock('../features/cards/api', () => ({ cards: { list: async () => [] } }))
vi.mock('../features/assets/api', () => ({ assets: { list: async () => [], url: id => id } }))
vi.mock('../features/jobs/api', () => ({ jobs: { list: async () => [] }, statusName: {} }))
vi.mock('../lib/http', () => ({ request: async () => [] }))
it('starts a manually editable document without invoking a model', async () => {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/create', component: CreatePage }] })
  await router.push('/create'); await router.isReady()
  const wrapper = mount(CreatePage, { global: { plugins: [router] } })
  await flushPromises()
  await wrapper.findAll('button').find(b => b.text().includes('也可以直接开始写')).trigger('click')
  expect(wrapper.find('.copy-editor textarea').exists()).toBe(true)
})
