import { mount, flushPromises } from '@vue/test-utils'
import { it, expect, vi } from 'vitest'
import AudioEditor from './AudioEditor.vue'
vi.mock('../../features/assets/api', () => ({ assets: { list: async () => [], url: x => x } }))
vi.mock('../../lib/http', () => ({ request: async () => ({ voices: [{ id: 'longanlingxin', name: '女声' }], default_voice: 'longanlingxin' }) }))
it('edits actual subtitle times and labels them as manual', async () => {
  const wrapper = mount(AudioEditor, { props: { modelValue: { audio_asset_id: 'audio', duration_ms: 3000, text: '你好', cues: [{ id: 'a', text: '你好', start_ms: 100, end_ms: 2000, timing_source: 'word' }] } } })
  await flushPromises()
  await wrapper.find('[aria-label="字幕 1 开始时间"]').setValue(0.5)
  const next = wrapper.emitted('update:modelValue').at(-1)[0]
  expect(next.cues[0].start_ms).toBe(500)
  expect(next.cues[0].timing_source).toBe('manual')
})
