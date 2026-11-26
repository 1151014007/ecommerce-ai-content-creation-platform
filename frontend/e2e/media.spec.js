import { test, expect } from '@playwright/test'
import { login, product, openWork, api } from './helpers'
import fs from 'node:fs'
import path from 'node:path'
test('layout renders real long image and works survive page reload', async ({ page }) => {
  await login(page); const { card } = await product(page)
  await openWork(page, { title: '商品详情', kind: 'layout', card_revision_id: card.id, asset_ids: card.data.asset_ids })
  await page.getByLabel('设计物料类型').selectOption('detail')
  await page.getByRole('button', { name: '套用预设' }).click()
  await expect(page.locator('.module-row')).toHaveCount(4)
  await page.getByRole('button', { name: '渲染设计' }).click()
  await expect(page.getByAltText('实际渲染的设计物料')).toBeVisible({ timeout: 30000 })
  const image = page.getByAltText('实际渲染的设计物料')
  await expect.poll(() => image.evaluate(i => i.naturalHeight)).toBe(3400)
  await page.reload(); await expect(image).toBeVisible()
  await page.locator('.main-nav').getByText('作品', { exact: true }).click()
  await expect(page.locator('.work-info')).toContainText(['商品详情'])
})
test('editable subtitle draft and actual H264 timeline export', async ({ page }) => {
  await login(page); const { asset, card } = await product(page)
  const token = (await page.context().cookies()).find(c => c.name === 'creator_csrf').value
  const audio = await (await page.request.post('/api/v1/assets', { headers: { 'X-CSRF-Token': token }, multipart: {
    file: { name: 'tone.wav', mimeType: 'audio/wav', buffer: fs.readFileSync(path.resolve('e2e/fixtures/tone.wav')) } } })).json()
  await openWork(page, { title: '字幕校对', kind: 'audio', asset_ids: [audio.id], document: { audio_asset_id: audio.id, duration_ms: 2000,
    text: '轻松随行', cues: [{ id: 'cue', text: '轻松随行', start_ms: 0, end_ms: 1800, timing_source: 'manual' }] } })
  await page.getByLabel('字幕 1 文字').fill('从容出发')
  await page.getByRole('button', { name: /^保存/ }).first().click(); await page.reload()
  await expect(page.getByLabel('字幕 1 文字')).toHaveValue('从容出发')
  const video = await openWork(page, { title: '随行杯短片', kind: 'video', card_revision_id: card.id, asset_ids: [asset.id, audio.id],
    document: { kind: 'timeline', canvas: { width: 360, height: 640 }, fps: 24,
      shots: [{ id: 'shot', asset_id: asset.id, duration_ms: 2000 }], voice: { asset_id: audio.id, volume: 1 },
      subtitles: [{ id: 'cue', text: '从容出发', start_ms: 0, end_ms: 1800, timing_source: 'manual' }] } })
  await page.getByRole('button', { name: /渲染成片/ }).click()
  await expect(page.locator('.timeline-monitor video')).toBeVisible({ timeout: 30000 })
  const w = await api(page, `/works/${video.work_id}`, undefined, 'GET')
  expect(w.data.document.render_info.codec).toBe('h264')
  expect(w.data.document.render_info.has_audio).toBe(true)
})
