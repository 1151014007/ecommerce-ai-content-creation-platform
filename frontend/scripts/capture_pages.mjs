import { chromium } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
const origin = process.env.CREATOR_PREVIEW_ORIGIN || 'http://127.0.0.1:18083'
const stateFile = process.env.CREATOR_CASE_FILE || path.resolve('../.local/showcase-photos/case.json')
const output = path.resolve('../docs/screenshots')
const cases = JSON.parse(fs.readFileSync(stateFile, 'utf8'))
if (!process.env.CREATOR_PREVIEW_USERNAME || !process.env.CREATOR_PREVIEW_PASSWORD) throw new Error('Provide local preview credentials via environment')
fs.mkdirSync(output, { recursive: true })
const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined), headless: true })
const page = await browser.newPage({ viewport: { width: 1600, height: 1060 }, deviceScaleFactor: 1 })
const errors = []
page.on('pageerror', e => errors.push(e.message))
try {
  await page.goto(origin)
  await page.getByLabel('账号', { exact: true }).fill(process.env.CREATOR_PREVIEW_USERNAME)
  await page.getByLabel('密码', { exact: true }).fill(process.env.CREATOR_PREVIEW_PASSWORD)
  await page.getByRole('button', { name: '进入工作台' }).click()
  await page.locator('.main-nav').waitFor()
  async function capture(name, route, title) {
    await page.goto(origin + route)
    await page.locator('.main-nav').waitFor()
    await page.locator('.app-content h1, .canvas-tabs').first().waitFor()
    if (title) await page.waitForFunction(value => document.querySelector('[aria-label="作品名称"]')?.value === value, title)
    if (route === '/templates') await page.locator('.compact-recipe').first().waitFor()
    if (route === '/works') await page.locator('.work-card').first().waitFor()
    if (route === '/works' && cases.collection_query) await page.getByLabel('搜索作品名称').fill(cases.collection_query)
    if (route === '/settings') await page.locator('.settings-rows').first().waitFor()
    // Wait for owned images and fonts; screenshots do not replace functional checks.
    await page.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(i => i.complete ? null : new Promise(r => { i.onload = r; i.onerror = r }))) })
    await page.evaluate(async () => { for (const v of document.querySelectorAll('video')) { if (v.readyState < 2) await new Promise((resolve, reject) => { v.addEventListener('loadeddata', resolve, { once: true }); v.addEventListener('error', reject, { once: true }) }); v.muted = true; await v.play(); await new Promise(resolve => v.requestVideoFrameCallback(resolve)); v.pause() }; await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))) })
    const documentHeight = await page.evaluate(() => document.documentElement.scrollHeight)
    if (documentHeight > page.viewportSize().height) throw new Error('Workspace overflowed the capture viewport')
    await page.screenshot({ path: path.join(output, name), fullPage: false })
  }
  for (const [key, name] of [['copy.draft', '01-copy.png'], ['image.main', '02-product-image.png'], ['layout.detail', '03-detail.png'], ['audio.narration', '04-subtitles.png'], ['video.final', '05-video.png']]) {
    const r = await page.request.get(origin + '/api/v1/works/revisions/' + cases.works[key])
    if (!r.ok()) throw new Error('Showcase revision unavailable')
    const w = await r.json()
    await capture(name, '/create?work=' + w.work_id, w.data.title)
  }
  await capture('06-templates.png', '/templates')
  await capture('07-works.png', '/works')
  await capture('08-settings.png', '/settings')
  if (errors.length) throw new Error(`Page errors: ${errors.length}`)
  console.log('Captured 8 actual application pages; page errors: 0')
} finally { await browser.close() }
