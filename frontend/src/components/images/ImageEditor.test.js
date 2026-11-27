import { mount } from '@vue/test-utils'
import { it, expect } from 'vitest'
import ImageEditor from './ImageEditor.vue'
it('drops the old rendered preview when changing the canvas ratio', async () => {
  const w = mount(ImageEditor, { props: { modelValue: { canvas: { width: 1080, height: 1080, color: '#fff000' }, preview_asset_id: 'old-square', text_layers: [] }, assetIds: [] } })
  await w.get('[aria-label="画布比例"]').setValue('3:4')
  const d = w.emitted('update:modelValue').at(-1)[0]
  expect(d.canvas.height).toBe(1440)
  expect(d.preview_asset_id).toBeNull()
})
