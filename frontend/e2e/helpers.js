import { expect } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
export async function login(page) {
  await page.goto('/'); await page.getByLabel('账号', { exact: true }).fill('browser-test')
  await page.getByLabel('密码', { exact: true }).fill('isolated-browser-password')
  await page.getByRole('button', { name: '进入工作台' }).click()
  await expect(page.locator('.main-nav')).toBeVisible()
}
export async function api(page, route, data, method = 'POST') {
  const token = (await page.context().cookies()).find(c => c.name === 'creator_csrf').value
  const r = await page.request.fetch('/api/v1' + route, { method, data, headers: { 'X-CSRF-Token': token } })
  expect(r.ok(), `${method} ${route}: ${await r.text()}`).toBeTruthy()
  return r.json()
}
export async function product(page) {
  const token = (await page.context().cookies()).find(c => c.name === 'creator_csrf').value
  const r = await page.request.post('/api/v1/assets', { headers: { 'X-CSRF-Token': token }, multipart: {
    file: { name: 'product.png', mimeType: 'image/png', buffer: fs.readFileSync(path.resolve('e2e/fixtures/product.png')) }, source: 'self_created' } })
  expect(r.ok()).toBeTruthy()
  const asset = await r.json()
  const card = await api(page, '/cards', { product_name: '随行杯', sku: 'SKY-350', brand: '日常器物', asset_ids: [asset.id],
    facts: [{ id: 'capacity', name: '容量', value: '350ml', confirmed: true, source: '作者提供参数' }] })
  return { asset, card }
}
export async function openWork(page, data) { const w = await api(page, '/works', data); await page.goto(`/create?work=${w.work_id}`); await expect(page.getByLabel('作品名称')).toHaveValue(data.title); return w }
