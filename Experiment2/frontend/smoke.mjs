// Read-only smoke checks. Run against a local instance with papers and pictures already indexed.
import { chromium } from 'playwright-core'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'

const url = new URL(process.env.LUMEN_URL || 'http://127.0.0.1:8765')
assert.ok(['127.0.0.1', 'localhost'].includes(url.hostname), 'Use a local Lumen address')
const out = process.env.LUMEN_SHOTS
const query = process.env.LUMEN_PAPER_QUERY || 'Transformer 的核心架构是什么？'
const imageQuery = process.env.LUMEN_IMAGE_QUERY || '一只猫'
const longWait = { timeout: 187650 }
if (out) await mkdir(resolve(out), { recursive: true })
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }),
})
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 1030 },
    locale: 'zh-CN',
    colorScheme: 'light',
  })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('response', (r) => {
    if (r.status() >= 400) errors.push([r.url(), r.status()])
  })
  const snapshot = async (name) => {
    await page.waitForTimeout(420)
    await page.waitForFunction(
      () =>
        [...document.images].every((image) => {
          const box = image.getBoundingClientRect()
          return box.top >= innerHeight || box.bottom <= 0 || image.complete
        }),
      undefined,
      { timeout: 45000 }
    )
    await page.mouse.move(2, 2)
    const overflow = await page.evaluate(() =>
      [...document.querySelectorAll('main, .page, .shell, .dialogue')]
        .filter((e) => e.clientWidth && e.scrollWidth > e.clientWidth + 1)
        .map((e) => [e.className, e.scrollWidth, e.clientWidth])
    )
    if (out) await page.screenshot({ path: resolve(out, name + '.png') })
    assert.deepEqual(overflow, [], name + ' horizontal overflow')
  }
  const visit = async (id, name = id) => {
    await page.locator('.sidebar button').getByText(id, { exact: true }).click()
    await snapshot(name)
  }
  const { items, profile } = await (
    await page.request.get(new URL('/api/state', url).href, { timeout: 60000 })
  ).json()
  const extended = profile === 'lite' || process.env.LUMEN_FULL_QA === '1'
  await page.goto(url.href)
  await page.locator('.home').waitFor()
  await snapshot('home')
  await page.locator('.import-top').click()
  await page.locator('.drop').waitFor()
  await snapshot('import')
  await page.keyboard.press('Escape')
  await page.keyboard.press('Control+k')
  await page.locator('.find-modal').waitFor()
  await page.keyboard.press('Escape')
  if (items.some((i) => i.kind === 'paper')) {
    await visit('文献库', 'library')
    await page.locator('.row-main').first().click()
    await page.locator('.sheet canvas').waitFor()
    await page.locator('.pdf-text span').first().waitFor()
    await snapshot('reader')
    if (await page.getByTitle('下一页').isEnabled()) {
      await page.getByTitle('下一页').click()
      await page.locator('.sheet canvas').waitFor()
      assert.equal(await page.getByLabel('页码').inputValue(), '2')
    }
    await page.keyboard.press('Escape')
    await visit('智能搜索', 'search-empty')
    await page.locator('.search-box input[type="search"]').fill(query)
    await page.locator('.search-box input[type="search"]').press('Enter')
    await page.locator('.paper-row.hit').first().waitFor(longWait)
    await snapshot('search')
    await page.locator('.paper-row.hit .row-main').first().click()
    await page.locator('.pdf-text span').first().waitFor()
    await snapshot('evidence')
    console.log('Matching text spans:', await page.locator('.pdf-text .found').count())
    console.log('First result:', await page.locator('.reader-top h3').innerText())
    await page.keyboard.press('Escape')
    await visit('关联网络', 'graph')
    await page.locator('.canvas-zone g[role="button"]').first().waitFor()
    await snapshot('graph')
    if (extended) {
      await visit('文献库', 'library')
      for (const checkbox of (await page.locator('.paper-row input').all()).slice(0, 4)) await checkbox.check()
      await page.locator('.selection').getByText('整理', { exact: true }).click()
      await page.getByText('分析并预览', { exact: true }).click()
      await page.locator('.plan-row').first().waitFor(longWait)
      await snapshot('preview')
    }
  }
  if (items.some((i) => i.kind === 'image')) {
    await visit('图片库', 'gallery')
    await page.locator('.photo-tile button').first().click()
    await page.locator('.image-scroll img').waitFor()
    await snapshot('photo')
    await page.getByText('查找相似图片', { exact: true }).click()
    await page.locator('.view-search .photo-tile').first().waitFor(longWait)
    await snapshot('similar')
    const imageSearch = page.locator('.search-box input[type="search"]')
    await imageSearch.fill(imageQuery)
    const result = page.waitForResponse((response) => response.url().endsWith('/api/search'), longWait)
    await imageSearch.press('Enter')
    await result
    await page.locator('.view-search .photo-tile').first().waitFor(longWait)
    await snapshot('image-search')
  }
  await visit('研究助手', 'chat')
  if (extended && items.some((i) => i.kind === 'paper')) {
    await page.locator('.composer textarea').fill(query)
    await page.locator('.composer textarea').press('Enter')
    await page.locator('.sources button').first().waitFor(longWait)
    await page.locator('.turn .prose').first().waitFor(longWait)
    await page.locator('.composer button[title="发送"]').waitFor(longWait)
    await page.locator('.turn .answer-label').first().scrollIntoViewIfNeeded()
    await page.locator('.chat-scroll').evaluate((el) => (el.scrollTop = 0))
    await snapshot('answer')
    const cite = page.locator('.turn .cite').first()
    if (profile === 'lite') assert.ok(await cite.isVisible(), 'inline references')
    if (await cite.isVisible()) {
      await cite.click()
      await page.locator('.sheet canvas').waitFor()
      await page.keyboard.press('Escape')
    }
  }
  await visit('智能整理', 'organize')
  await visit('偏好设置', 'settings')
  await page.getByRole('button', { name: '切换深色' }).click()
  await visit('工作台', 'dark')
  await page.getByTitle('浅色模式').click()
  await page.setViewportSize({ width: 390, height: 844 })
  await snapshot('mobile')
  for (const name of ['papers', 'images', 'graph', 'settings', 'star', 'chat', 'organize', 'search']) {
    await page.goto(url.href + '#' + name)
    await page.locator('.view-' + name).waitFor()
    await snapshot('mobile-' + name)
  }
  assert.deepEqual(errors, [])
  console.log('UI smoke passed for', items.length, 'resources')
} finally {
  await browser.close()
}
