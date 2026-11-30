import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'

// Run against a local Vite server. All API requests use in-memory fixtures.
const browser = await chromium.launch({ channel: 'chrome', headless: true })
try {
  const page = await browser.newPage({ viewport: { width: 375, height: 800 } })
  const chats = [], messages = new Map(), docs = ['A','B'].map(name => ({
    id:crypto.randomUUID(), original_filename:name+'.txt', ai_status:'ready', status:'completed',
  }))
  let fail = false, lastInput
  const quote = 'Copper is conductive.'
  const source = { document_id:docs[0].id, filename:'A.txt', chunk_id:'abc', chunk_index:0, excerpt:quote, page:null }
  await page.route('**/api/v1/**', async route => {
    const path = new URL(route.request().url()).pathname.slice('/api/v1/'.length)
    const [group,id,op] = path.split('/')
    const method = route.request().method()
    const reply = value => route.fulfill({json:value})
    if (group==='health') return reply({status:'ok',application:'RecallAI',version:'0.1.0'})
    if (group==='documents') return reply(op==='chunks' ? [source] : docs)
    if (group==='projects') return reply([])
    assert.equal(group,'conversations')
    if (!id) {
      if(method==='GET') return reply(chats)
      const c={id:crypto.randomUUID(),title:'New conversation'};chats.push(c);messages.set(c.id,[]);return reply(c)
    }
    const chat=chats.find(c=>c.id===id), rows=messages.get(id)
    if(op==='messages') {
      if(method==='DELETE')rows.length=0
      return reply(rows)
    }
    if(op==='turns'){
      const body=route.request().postDataJSON();lastInput=body
      await new Promise(done=>setTimeout(done,200))
      if(fail){fail=false;return route.fulfill({status:503,json:{error:{message:'Provider unavailable'}}})}
      if(!rows.length) chat.title=body.query
      rows.push({id:crypto.randomUUID(),role:'user',content:body.query,created_at:new Date().toISOString(),response_metadata:{input:body}})
      rows.push({id:body.request_id,role:'assistant',content:'**Copper** conducts. [1]',created_at:new Date().toISOString(),
        response_metadata:{sources:[source],suggestions:['Explain conductivity.']}})
      return reply(rows.at(-1))
    }
    if(method==='PATCH'){chat.title=route.request().postDataJSON().title;return reply(chat)}
    if(method==='DELETE'){chats.splice(chats.indexOf(chat),1);return reply({})}
    return reply(chat)
  })
  await page.goto(process.env.RECALLAI_UI_URL || 'http://127.0.0.1:5173/chats')
  const click = name=>page.getByRole('button',{name,exact:true}).click()
  await click('New chat')
  await page.getByRole('combobox',{name:'Task',exact:true}).selectOption('summary')
  await page.getByLabel('A.txt',{exact:true}).check()
  await page.getByRole('combobox',{name:'Summary type',exact:true}).selectOption('detailed')
  await click('Send')
  await page.getByRole('status').filter({hasText:'Generating'}).first().waitFor()
  await page.locator('.chat-message.assistant strong').getByText('Copper',{exact:true}).count()
  await page.locator('.chat-message.assistant a[href^="#citation"]').click()
  assert.ok(await page.locator('details').evaluate(el=>el.open))
  await click('View supporting passage')
  await page.locator('details p').getByText(quote).waitFor()
  assert.equal(lastInput.summary_type,'detailed')
  assert.deepEqual(lastInput.document_ids,[docs[0].id])
  await click('New chat')
  await page.getByRole('combobox',{name:'Task',exact:true}).selectOption('compare')
  await page.getByLabel('A.txt',{exact:true}).check();await page.getByLabel('B.txt',{exact:true}).check()
  fail=true;await click('Send');await page.getByRole('alert').getByText(/Provider unavailable/).waitFor()
  await click('Retry failed response')
  await page.locator('.chat-message.assistant').waitFor()
  assert.deepEqual(lastInput.document_ids,docs.map(d=>d.id))
  await click('Detailed summary');assert.equal(await page.locator('.chat-message.user').innerText().then(t=>t.includes('Detailed summary')),true)
  await page.reload();await click('Detailed summary');await page.locator('.chat-message.assistant').waitFor()
  await click('Rename');await page.getByLabel('Conversation title').fill('Materials');await click('Save');await page.getByRole('heading',{name:'Materials'}).waitFor()
  await page.getByLabel('Search conversations').fill('Materials')
  assert.equal(await page.locator('aside button').filter({hasText:'Compare these documents'}).count(),0)
  for(const width of [375,1280]){
    await page.setViewportSize({width,height:800});assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  }
  page.once('dialog',d=>d.accept());await click('Clear');await page.getByText('Choose your sources and ask a question to start.').waitFor()
  page.once('dialog',d=>d.accept());await click('Delete');await page.getByRole('heading',{name:'New conversation'}).waitFor()
  console.log('Chrome chat workflow passed at mobile and desktop widths.')
} finally { await browser.close() }
