// Read-only integration check for a running dual-model Pro server and course samples.
import { chromium } from 'playwright-core'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'

const url = new URL(process.env.LUMEN_URL || 'http://127.0.0.1:18765/')
assert.ok(['127.0.0.1', 'localhost'].includes(url.hostname))
const out = process.env.LUMEN_SHOTS
if (out) await mkdir(resolve(out), { recursive: true })
const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }),
})
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 960 },
    locale: 'zh-CN',
    colorScheme: 'light',
  })
  const errors = []
  page.on('pageerror', (err) => errors.push(err.message))
  const nav = (name) => page.locator('.sidebar button').getByText(name, { exact: true }).click()
  const shot = async (name) => {
    if (!out) return
    await page.mouse.move(0, 0)
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({ path: resolve(out, name + '.png'), animations: 'disabled' })
  }
  const ask = async (question) => {
    const input = page.locator('.composer textarea:visible')
    await input.fill(question)
    await input.press('Enter')
    await page.locator('.turn .sources button:visible').first().waitFor({ timeout: 180000 })
    await page.locator('.composer button[title="发送"]:visible').waitFor({ timeout: 180000 })
    assert.equal(await page.locator('.turn .warning').count(), 0)
    assert.ok((await page.locator('.turn:visible').last().innerText()).length > question.length)
  }
  await page.goto(url.href)
  await page.locator('.home').waitFor()
  await nav('偏好设置')
  const panel = await page.locator('.view-settings').innerText()
  for (const name of ['Qwen3-32B-AWQ', 'Qwen2.5-VL-7B-Instruct', 'BAAI/bge-reranker-v2-m3'])
    assert.ok(panel.includes(name), name)
  await nav('图片库')
  await page.locator('.filter-q input').fill('000000000025')
  await page.locator('.photo-tile button').first().click()
  await page.locator('.image-scroll img').evaluate((img) => img.decode())
  await page.getByText('问答', { exact: true }).click()
  await ask('照片中的主要动物是什么？它在做什么？请用两句话描述画面中的细节。')
  await shot('pro-vision')
  await page.locator('.overlay button[title="关闭"]').first().click()
  await nav('文献库')
  for (const key of ['Denoising Diffusion Probabilistic Models', 'Denoising Diffusion Implicit Models']) {
    await page.locator('.filter-q input').fill(key)
    await page.locator('.paper-row input[type=checkbox]').first().check()
  }
  await page.getByTitle('最多选择 12 篇文献').click()
  await ask('DDPM 和 DDIM 的前向过程、采样方式有什么区别？每篇各用一句中文概括，并分别引用依据。')
  await page.locator('.chat-scroll').evaluate((el) => {
    el.scrollTop = 0
  })
  await shot('pro-comparison')
  await page.locator('.turn .cite').first().click({ timeout: 15000 })
  await page.locator('.sheet canvas').waitFor()
  assert.deepEqual(errors, [])
  console.log('Verified separate models, vision, DDPM/DDIM comparison and citation navigation')
} finally {
  await browser.close()
}
