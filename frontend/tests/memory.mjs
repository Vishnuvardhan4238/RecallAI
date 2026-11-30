import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'

const browser = await chromium.launch({ channel: 'chrome', headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  const pageErrors = []
  page.on('pageerror',error=>pageErrors.push(error.message))
  const project = { id: crypto.randomUUID(), name: 'Orion' }
  const memories = [
    { id: crypto.randomUUID(), project_id: project.id, content: 'Orion uses FastAPI.', category: 'project',
      pinned: false, source_type: 'user', created_at: new Date().toISOString(), importance: .8, confidence: 1,
      subject: 'Orion', predicate: 'uses', object: 'FastAPI' },
    { id: crypto.randomUUID(), project_id: project.id, content: 'FastAPI serves Orion.', category: 'knowledge',
      pinned: false, source_type: 'user', created_at: new Date().toISOString(), importance: .7, confidence: 1,
      subject: null, predicate: null, object: null },
  ]
  for (let i = 0; i < 22; i++) memories.push({ ...memories[1], id: crypto.randomUUID(),
    content: `Unrelated knowledge ${i}.`, project_id: null })
  const chats = []
  let lastSearch, lastChat, conflictOn = false
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname.slice('/api/v1/'.length)
    const method = route.request().method()
    const body = method === 'POST' || method === 'PATCH' || method === 'PUT' ? route.request().postDataJSON() : null
    const reply = data => route.fulfill({ json: data })
    if (path === 'health/live') return reply({ status: 'ok', application: 'RecallAI', version: '0.1.0' })
    if (path === 'projects') return reply(method === 'POST' ? project : [project])
    if (path === 'memories/settings') return reply({ auto_conversations: false, auto_documents: false, retrieval_enabled: true })
    if (path === 'memory-conflicts') return reply(conflictOn ? [[memories[0], memories.at(-1)]] : [])
    if (path === 'memory-conflicts/resolve') { conflictOn = false; return reply({ resolved: 1 }) }
    if (path === 'memories' && method === 'GET') return reply(memories)
    if (path === 'memories' && method === 'POST') {
      const item = { ...memories[0], ...body, id: crypto.randomUUID(), created_at: new Date().toISOString() }
      memories.push(item); conflictOn = !!item.subject; return reply(item)
    }
    if (path.startsWith('memories/graph')) return reply({
      nodes: [
        { id: project.id, label: project.name, kind: 'project', detail: {} },
        ...memories.map(m => ({ id: m.id, label: m.content, kind: 'memory', detail: m })),
      ],
      edges: [
        { from_id: project.id, to_id: memories[0].id, relation: 'contains', evidence: null, inferred: false },
        { from_id: memories[0].id, to_id: memories[1].id, relation: 'related_to', evidence: 'Explicit link', inferred: false },
        { from_id: memories[0].id, to_id: memories.at(-1).id, relation: 'explains', evidence: 'Distant neighbor', inferred: false },
      ],
    })
    if (path.startsWith('memories/') && method === 'PATCH') {
      const item = memories.find(m => path.endsWith(m.id)); Object.assign(item, body); return reply(item)
    }
    if (path.endsWith('/history')) return reply([{ content: 'Orion once used Flask.', reason: 'edited', created_at: new Date().toISOString() }])
    if (path.startsWith('memories/') && method === 'DELETE') {
      memories.splice(memories.findIndex(m => path.endsWith(m.id)), 1); return reply({})
    }
    if (path === 'knowledge/search') {
      lastSearch = body
      return reply([{ kind: 'memory', id: memories[0].id, title: 'project', preview: memories[0].content, score: .8 }])
    }
    if (path === 'documents') return reply([])
    if (path === 'conversations' && method === 'GET') return reply(chats)
    if (path === 'conversations' && method === 'POST') {
      lastChat = body; const chat = { id: crypto.randomUUID(), title: 'New conversation', project_id: body.project_id }
      chats.push(chat); return reply(chat)
    }
    if (path.includes('/messages')) return reply([])
    return reply({})
  })

  await page.goto(process.env.RECALLAI_UI_URL || 'http://127.0.0.1:5173/memory')
  await page.getByText('Orion uses FastAPI.', { exact: true }).waitFor()
  await page.getByLabel('Search memories').fill('FastAPI')
  await page.getByRole('button', { name: 'Graph view' }).click()
  await page.getByRole('group', { name: 'Knowledge graph' }).waitFor()
  await page.getByRole('heading',{name:'Relationships',exact:true}).waitFor()
  await page.locator('[data-node="'+memories[0].id+'"]').click()
  await page.getByLabel('Node details').getByRole('heading',{name:'Orion uses FastAPI.'}).waitFor()
  await page.getByRole('button',{name:'Previous focus'}).click()
  await page.getByRole('button', { name: 'List view' }).click()
  await page.getByLabel('Search memories').fill('')
  await page.getByLabel('Category filter').selectOption('project')
  assert.equal(await page.getByText('FastAPI serves Orion.', { exact: true }).count(), 0)
  await page.getByLabel('Category filter').selectOption('')
  await page.getByRole('button', { name: 'History' }).first().click()
  await page.getByText('Orion once used Flask.', { exact: false }).waitFor()
  await page.getByLabel('Save a memory').fill('Orion uses Neon PostgreSQL.')
  await page.getByText('Structured fact for conflict review').click()
  await page.getByLabel('Subject').fill('Orion')
  await page.getByLabel('Relation').fill('uses')
  await page.getByLabel('Value').fill('Neon PostgreSQL')
  await page.getByRole('button', { name: 'Save memory' }).click()
  await page.getByText('Orion uses Neon PostgreSQL.', { exact: true }).waitFor()
  await page.getByRole('heading', { name: 'Review conflicting facts' }).waitFor()
  await page.getByRole('button', { name: 'Different contexts' }).first().click()
  await page.getByLabel('Context difference').fill('Backend and database technologies are distinct.')
  await page.getByRole('button',{name:'Save',exact:true}).click()
  await page.getByRole('heading', { name: 'Review conflicting facts' }).waitFor({ state: 'detached' })
  await page.getByRole('button', { name: 'Pin', exact: true }).first().click()
  const added = page.locator('li').filter({ hasText: 'Orion uses Neon PostgreSQL.' }).first()
  await added.getByRole('button', { name: 'Edit' }).click()
  await page.getByLabel('Memory content').fill('Orion uses Neon PostgreSQL and FastAPI.')
  await page.getByRole('button',{name:'Save changes'}).click()
  await page.getByText('Orion uses Neon PostgreSQL and FastAPI.', { exact: true }).waitFor()
  page.once('dialog', dialog => dialog.accept())
  await page.locator('li').filter({ hasText: 'Orion uses Neon PostgreSQL and FastAPI.' }).first()
    .getByRole('button', { name: 'Delete' }).click()
  await page.getByText('Orion uses Neon PostgreSQL and FastAPI.', { exact: true }).waitFor({ state: 'detached' })

  await page.goto(new URL('/search',page.url()).href)
  await page.getByLabel('Search', { exact: true }).fill('FastAPI')
  await page.locator('form label').last().locator('select').selectOption(project.id)
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await page.getByText('Orion uses FastAPI.', { exact: true }).waitFor()
  assert.equal(lastSearch.project_id, project.id)
  await page.getByRole('link', { name: 'Open memory' }).click()
  await page.locator('.focused-memory').getByText('Orion uses FastAPI.', { exact: true }).waitFor()

  await page.goto(new URL('/chats',page.url()).href)
  await page.getByLabel('Project context').selectOption(project.id)
  await page.getByRole('button', { name: 'New chat' }).click()
  assert.equal(lastChat.project_id, project.id)
  await page.getByLabel('Project context').selectOption('')
  assert.equal(await page.getByLabel('Project context').inputValue(), '')
  for (const width of [375, 1280]) {
    await page.setViewportSize({ width, height: 800 })
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  }
  assert.deepEqual(pageErrors, [])
  console.log('Chrome memory, graph, search and project chat checks passed at mobile and desktop widths.')
} finally { await browser.close() }
