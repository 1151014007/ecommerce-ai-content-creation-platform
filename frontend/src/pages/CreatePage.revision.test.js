import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import { it, expect, vi } from 'vitest'
import CreatePage from './CreatePage.vue'
const mocks = vi.hoisted(() => ({ get: vi.fn(), save: vi.fn(), revision: vi.fn() }))
vi.mock('../features/works/api', () => ({ works: mocks }))
vi.mock('../features/cards/api', () => ({ cards: { list: async () => [] } }))
vi.mock('../features/assets/api', () => ({ assets: { list: async () => [], url: x => x } }))
vi.mock('../features/jobs/api', () => ({ jobs: { list: async () => [] }, statusName: {} }))
vi.mock('../lib/http', () => ({ request: async p => p.startsWith('/cards/revisions/') ? { id: p.split('/').at(-1), data: { product_name: p.split('/').at(-1) } } : [] }))
it.each(['task', 'history'])('adopts the exact card together with a %s revision', async type => {
  const data = { title: '当前稿', kind: 'copy', card_revision_id: 'card-B', asset_ids: [], document: { blocks: [] }, brand_recipe: {} }
  const b = { id: 'B', work_id: 'work', revision: 2, head_revision: 3, data }
  const a = { ...b, id: 'A', data: { ...data, title: '原稿', card_revision_id: 'card-A' } }
  mocks.get.mockResolvedValue(b); mocks.revision.mockResolvedValue(a); mocks.save.mockResolvedValue(a)
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/create', component: CreatePage }] })
  await router.push('/create?work=work'); await router.isReady()
  const w = mount(CreatePage, { global: { plugins: [router] } })
  await flushPromises()
  if (type === 'task') w.findComponent({ name: 'TaskDrawer' }).vm.$emit('open-result', { result: { proposed_revision_id: 'A' } })
  else {
    await w.findAll('button').find(x => x.text() === '更多 ···').trigger('click')
    await w.findAll('button').find(x => x.text() === '版本历史与对比').trigger('click')
    w.findComponent({ name: 'RevisionCompare' }).vm.$emit('adopted', a)
  }
  await flushPromises()
  await w.findAll('button').find(x => x.text().startsWith('保存')).trigger('click')
  await flushPromises()
  expect(mocks.save.mock.calls.at(-1)[1].card_revision_id).toBe('card-A')
  w.unmount()
})
