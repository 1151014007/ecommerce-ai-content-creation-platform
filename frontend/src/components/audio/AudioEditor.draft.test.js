import { mount, flushPromises } from '@vue/test-utils'
import { it, expect, vi } from 'vitest'
import AudioEditor from './AudioEditor.vue'
vi.mock('../../features/assets/api', () => ({ assets: { list: async () => [], url: id => id } }))
vi.mock('../../lib/http', () => ({ request: async () => ({ voices: [] }) }))
it('persists edited voice text and invalidates the old recording and cues', async () => {
  const w = mount(AudioEditor, { props: { modelValue: { text: '旧口播', audio_asset_id: 'old', cues: [{ id: 'x', text: '旧口播', start_ms: 0, end_ms: 1000, timing_source: 'word' }], duration_ms: 1000 } } })
  await flushPromises()
  await w.find('.voice-script').setValue('新口播')
  const d = w.emitted('update:modelValue')?.at(-1)?.[0]
  expect(d?.text).toBe('新口播')
  expect(d.audio_asset_id).toBeNull()
  expect(d.cues).toEqual([])
  expect(d.needs_revoice).toBe(true)
  w.unmount()
})
