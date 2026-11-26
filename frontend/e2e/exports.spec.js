import { test, expect } from '@playwright/test'
import { login, product, openWork } from './helpers'
test('checked revision produces an actual downloadable content zip', async ({ page }) => {
  await login(page); const { card } = await product(page)
  await openWork(page, { title: '上新文案', kind: 'copy', card_revision_id: card.id, document: { blocks: [{ id: 'a', type: 'heading', text: '随行杯 350ml', fact_refs: ['capacity'] }] } })
  await page.getByRole('button', { name: '更多 ···' }).click(); await page.getByRole('button', { name: '检查并导出内容包' }).click()
  await page.locator('.review-checkbox input').check()
  const pending = page.waitForEvent('download')
  await page.getByRole('button', { name: '确认并下载 ZIP' }).click()
  const file = await pending
  expect(file.suggestedFilename()).toBe('content-v1.zip')
  const stream = await file.createReadStream(), chunks = []
  for await (const c of stream) chunks.push(c)
  expect(Buffer.concat(chunks).subarray(0, 2).toString()).toBe('PK')
  await expect(page.getByRole('dialog')).toContainText('已建立版本内容包')
})
