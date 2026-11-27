import { test, expect } from '@playwright/test'
import { login, api } from './helpers'

test('long collections scroll inside the workspace and keep navigation aligned', async ({ page }) => {
  await login(page)
  for (let i = 0; i < 15; i++) {
    await api(page, '/works', { title: `长列表排版检查 ${i + 1}`, kind: 'copy', document: {} })
  }
  await page.setViewportSize({ width: 1440, height: 800 })
  await page.goto('/works')
  await expect(page.locator('.work-card').nth(14)).toBeAttached()
  const main = page.locator('.app-content')
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollHeight)).toBe(800)
  expect(await main.evaluate(el => el.scrollHeight > el.clientHeight)).toBe(true)
  await page.locator('.work-card').last().scrollIntoViewIfNeeded()
  await expect(page.locator('.work-card').last()).toBeInViewport()
  await expect(page.locator('.rail-brand')).toBeInViewport()
  await expect(page.locator('.rail-user')).toBeInViewport()
  for (const width of [1280, 768, 390]) {
    await page.setViewportSize({ width, height: 800 })
    const dimensions = await page.evaluate(() => ({
      height: document.documentElement.scrollHeight,
      width: document.documentElement.scrollWidth,
      railBottom: document.querySelector('.app-rail').getBoundingClientRect().bottom,
      mainBottom: document.querySelector('.app-content').getBoundingClientRect().bottom,
    }))
    expect(dimensions.height).toBe(800)
    expect(dimensions.width).toBe(width)
    expect(dimensions.railBottom).toBe(dimensions.mainBottom)
  }
})
