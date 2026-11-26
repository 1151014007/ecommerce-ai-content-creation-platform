import { mount, flushPromises } from '@vue/test-utils'
import { it, expect, vi } from 'vitest'
import ShotGenerator from './ShotGenerator.vue'
vi.mock('../../features/assets/api', () => ({ assets: { list: async () => [{ id: 'frame', name: '主图.png', mime: 'image/png', width: 1080, height: 1080 }], url: id => id } }))
it('previews a bounded shot from an asset ID and keeps existing shots', async () => {
  const wrapper = mount(ShotGenerator, { props: { modelValue: { shots: [] }, assetIds: ['frame'] } })
  await flushPromises()
  await wrapper.find('textarea').setValue('镜头缓慢推近')
  await wrapper.findAll('button').find(b => b.text().includes('预览图生镜头')).trigger('click')
  expect(wrapper.emitted('run')[0][0]).toMatchObject({ operation: 'video.generate', params: { asset_id: 'frame', duration: 3, resolution: '480P' } })
})
