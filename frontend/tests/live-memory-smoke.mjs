import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'

// Read-only browser smoke against the configured local API. No records are changed.
const browser = await chromium.launch({ channel: 'chrome', headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  const failures = []
  page.on('pageerror', error => failures.push(error.message))
  await page.goto('http://127.0.0.1:5173/memory')
  await page.getByRole('heading', { name: 'Memory', exact: true }).waitFor()
  await page.getByRole('button', { name: 'Graph view' }).click()
  await page.getByRole('group', { name: 'Knowledge graph' }).waitFor()
  await page.goto('http://127.0.0.1:5173/search')
  await page.getByRole('heading', { name: 'Knowledge Search' }).waitFor()
  await page.goto('http://127.0.0.1:5173/chats')
  await page.getByLabel('Project context').waitFor()
  assert.deepEqual(failures, [])
  console.log('Read-only Chrome smoke passed against the local API for Memory, Graph, Search and Chat.')
} finally { await browser.close() }
