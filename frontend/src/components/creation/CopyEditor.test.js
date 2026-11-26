import { mount } from '@vue/test-utils'
import { it, expect } from 'vitest'
import CopyEditor from './CopyEditor.vue'
it('edits one real block without mutating the input snapshot', async () => {
  const doc = { kind: 'detail', blocks: [{ id: 'a', type: 'heading', text: '原标题', fact_refs: [] }, { id: 'b', type: 'paragraph', text: '350ml', fact_refs: ['capacity'] }] }
  const wrapper = mount(CopyEditor, { props: { modelValue: doc } })
  await wrapper.find('textarea').setValue('新的标题')
  const updated = wrapper.emitted('update:modelValue').at(-1)[0]
  expect(updated.blocks[0].text).toBe('新的标题')
  expect(updated.blocks[1].text).toBe('350ml')
  expect(doc.blocks[0].text).toBe('原标题')
})
