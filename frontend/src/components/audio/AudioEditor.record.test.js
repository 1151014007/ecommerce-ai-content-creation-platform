import { mount, flushPromises } from '@vue/test-utils'
import { it, expect, vi } from 'vitest'
import AudioEditor from './AudioEditor.vue'
const upload = vi.hoisted(() => vi.fn(async () => ({ id: 'recording' })))
vi.mock('../../features/assets/api', () => ({ assets: { list: async () => [], upload, url: x => x } }))
vi.mock('../../lib/http', () => ({ request: async () => ({ voices: [] }) }))
it('stops microphone on leaving without uploading an abandoned recording', async () => {
  const stop = vi.fn()
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => ({ getTracks: () => [{ stop }] }) } })
  class Recorder { state = 'inactive'; start() { this.state = 'recording' }; stop() { this.state = 'inactive'; this.onstop?.() } }
  vi.stubGlobal('MediaRecorder', Recorder)
  const w = mount(AudioEditor, { props: { modelValue: {} } })
  await flushPromises()
  await w.findAll('button').find(b => b.text() === '语音转写').trigger('click')
  await w.findAll('button').find(b => b.text() === '录一段声音').trigger('click')
  await flushPromises()
  w.unmount(); await flushPromises()
  expect(stop).toHaveBeenCalled()
  expect(upload).not.toHaveBeenCalled()
  vi.unstubAllGlobals()
})
