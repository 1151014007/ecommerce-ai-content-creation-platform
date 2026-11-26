import { test, expect } from '@playwright/test'
import { login, product, openWork } from './helpers'
test('three local variants keep independent render results', async ({ page }) => {
  await login(page); const { asset, card } = await product(page)
  await openWork(page, { title: '商品配色', kind: 'image', card_revision_id: card.id, asset_ids: [asset.id], document: {
    canvas: { width: 320, height: 400, color: '#ffffff' }, foreground_asset_id: asset.id,
    transform: { x: 110, y: 130, width: 100, height: 200 }, text_layers: [] } })
  await page.getByRole('button', { name: '更多 ···' }).click(); await page.getByRole('button', { name: '生成三项配色变体' }).click()
  await expect(page.getByRole('dialog', { name: '配色变体' })).toContainText('0 次')
  await page.getByRole('button', { name: '生成三个版本' }).click()
  await expect(page.locator('.batch-items').getByText('已完成', { exact: true })).toHaveCount(3, { timeout: 30000 })
  await page.getByRole('button', { name: '查看版本' }).first().click()
  await expect(page.getByAltText('已渲染图片')).toBeVisible()
})
