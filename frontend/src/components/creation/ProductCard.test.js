import { mount } from '@vue/test-utils'
import { it, expect, vi } from 'vitest'
import ProductCard from './ProductCard.vue'
vi.mock('../../features/cards/api', () => ({ cards: { list: async () => [], create: vi.fn(), update: vi.fn() } }))
it('opens an existing reactive card for editing without changing its snapshot', async () => {
  const card = { id: 'r1', card_id: 'c1', revision: 1, data: { product_name: '随行杯', sku: 'A', facts: [], asset_ids: [] } }
  const wrapper = mount(ProductCard, { props: { modelValue: card } })
  await wrapper.findAll('button').find(b => b.text() === '编辑资料').trigger('click')
  expect(wrapper.find('.card-edit input').element.value).toBe('随行杯')
  await wrapper.find('.card-edit input').setValue('新名字')
  expect(card.data.product_name).toBe('随行杯')
})
