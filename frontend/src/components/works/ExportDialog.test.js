import { mount, flushPromises } from '@vue/test-utils'
import { it, expect, vi } from 'vitest'
import ExportDialog from './ExportDialog.vue'
const mocks = vi.hoisted(() => ({ request: vi.fn(), downloadFile: vi.fn() }))
vi.mock('../../lib/http', () => mocks)
it('resets acknowledgement and never exports a replacement revision during confirmation', async () => {
  let resolve
  mocks.request.mockImplementationOnce(() => new Promise(r => { resolve = r })).mockResolvedValue({ id: 'export', manifest: { files: [] } })
  const a = { id: 'A', content_hash: 'hash-A', revision: 1, data: { title: '稿A' } }
  const w = mount(ExportDialog, { props: { work: a } })
  await w.find('.review-checkbox input').setValue(true)
  await w.findAll('button').find(b => b.text() === '确认并下载 ZIP').trigger('click')
  await w.setProps({ work: { ...a, id: 'B', content_hash: 'hash-B', revision: 2 } })
  expect(w.find('.review-checkbox input').element.checked).toBe(false)
  resolve({}); await flushPromises()
  expect(mocks.request).toHaveBeenCalledTimes(1)
  expect(mocks.downloadFile).not.toHaveBeenCalled()
})
