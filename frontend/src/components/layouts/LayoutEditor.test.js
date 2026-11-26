import { mount } from '@vue/test-utils'
import { it, expect, vi } from 'vitest'
import LayoutEditor from './LayoutEditor.vue'
vi.mock('../../lib/http', () => ({ request: async () => [] }))
vi.mock('../../features/assets/api', () => ({ assets: { list: async () => [], url: x => x } }))
it('reorders editable detail modules and keeps every text layer', async () => {
  const doc = { kind: 'detail', canvas: { width: 1080, height: 1000 }, modules: [
    { id: 'a', title: '主视觉', height: 500, color: '#fff', transform: {}, text_layers: [{ id: 'ta', text: '商品标题', x: 20, y: 20, width: 800, font_size: 48, color: '#292a30' }] },
    { id: 'b', title: '参数', height: 500, color: '#fff', transform: {}, text_layers: [] }] }
  const wrapper = mount(LayoutEditor, { props: { modelValue: doc, assetIds: [] } })
  await wrapper.find('[aria-label="下移主视觉"]').trigger('click')
  const result = wrapper.emitted('update:modelValue').at(-1)[0]
  expect(result.modules.map(x => x.id)).toEqual(['b', 'a'])
  expect(result.modules[1].text_layers[0].text).toBe('商品标题')
  expect(doc.modules[0].id).toBe('a')
})
