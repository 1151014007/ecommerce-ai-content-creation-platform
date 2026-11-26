import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import { it, expect, vi } from 'vitest'
import CreatePage from './CreatePage.vue'
vi.mock('../features/cards/api', () => ({ cards: { list: async () => [] } }))
vi.mock('../features/assets/api', () => ({ assets: { list: async () => [], url: x => x } }))
vi.mock('../features/jobs/api', () => ({ jobs: { list: async () => [] }, statusName: {} }))
vi.mock('../lib/http', () => ({ request: async () => [] }))
it('marks a product or selected media change unsaved so late results cannot replace it', async () => {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/create', component: CreatePage }] })
  await router.push('/create'); await router.isReady()
  const w = mount(CreatePage, { global: { plugins: [router], stubs: { ProductCard: { template: '<button class="select-product" @click="$emit(\'update:modelValue\', { id: \'new-card\', data: { product_name: \'B\' } })">select</button>' } } } })
  await flushPromises()
  await w.find('.select-product').trigger('click')
  expect(w.find('.unsaved-dot').exists()).toBe(true)
  w.unmount()
})
it('persists the editable video timeline into the current document', async () => {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/create', component: CreatePage }] })
  await router.push('/create'); await router.isReady()
  const w = mount(CreatePage, { global: { plugins: [router] } })
  await flushPromises()
  await w.findAll('.canvas-tabs button').find(b => b.text() === '视频制作').trigger('click')
  await flushPromises()
  const editor = w.findComponent({ name: 'VideoEditor' })
  editor.vm.$emit('update:modelValue', { kind: 'timeline', shots: [{ id: 'shot' }] })
  await flushPromises()
  expect(editor.props('modelValue').shots).toEqual([{ id: 'shot' }])
  w.unmount()
})
