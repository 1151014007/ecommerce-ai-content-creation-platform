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
it('shows the saved canvas ratio when reopening portrait and custom images', async () => {
  const w = mount(ImageEditor, { props: { modelValue: { canvas: { width: 1080, height: 1440, color: '#ffffff' } }, assetIds: [] } })
  expect(w.get('[aria-label="画布比例"]').element.value).toBe('3:4')
  await w.setProps({ modelValue: { canvas: { width: 1080, height: 1920, color: '#ffffff' } } })
  expect(w.get('[aria-label="画布比例"]').element.value).toBe('9:16')
  await w.setProps({ modelValue: { canvas: { width: 600, height: 400, color: '#ffffff' } } })
  expect(w.get('[aria-label="画布比例"]').element.selectedOptions[0].textContent).toContain('600 × 400')
  expect(w.emitted('update:modelValue')).toBeUndefined()
})
