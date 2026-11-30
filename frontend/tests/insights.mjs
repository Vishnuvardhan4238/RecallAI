import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

const server = spawn('.venv/Scripts/python.exe',['-m','tests.proactive_browser_server'],{cwd:'../backend',windowsHide:true})
let browser
let frontend
try {
  const port = await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(Error('Test API startup timed out')),45000)
    server.once('exit',code=>{clearTimeout(timer);reject(Error('Test API exited '+code))})
    createInterface({input:server.stdout}).on('line',line=>{
      if(line.startsWith('TEST_PORT=')){clearTimeout(timer);resolve(Number(line.slice(10)))}
    })
  })
  const api='http://127.0.0.1:'+port+'/api/v1'
  for(let i=0;i<40;i++){
    try{if((await fetch(api+'/health/live')).ok)break}catch{}
    await new Promise(done=>setTimeout(done,250))
  }
  const saved=await fetch(api+'/memories',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({content:'Vector calculus for optimization',category:'knowledge',pinned:true})})
  assert.equal(saved.status,201)
  frontend=await preview({preview:{host:'127.0.0.1',port:0,open:false}})
  const origin='http://127.0.0.1:'+frontend.httpServer.address().port
  browser=await chromium.launch({channel:'chrome',headless:true})
  const page=await browser.newPage({viewport:{width:1280,height:850}})
  await page.route('**/api/v1/**',async route=>{
    const response=await route.fetch({url:api+route.request().url().split('/api/v1')[1]})
    await route.fulfill({response,headers:{...response.headers(),'access-control-allow-origin':origin}})
  })
  await page.goto(origin+'/intelligence')
  const button=name=>page.getByRole('button',{name,exact:true})
  await page.getByRole('heading',{name:'Vector calculus for optimization'}).waitFor({timeout:15000}).catch(async e=>{
    throw Error((await page.locator('body').innerText()).slice(-1200),{cause:e})
  })
  await page.getByText(/Recommended/).first().waitFor()
  await button('Refresh insights').click()
  page.once('dialog',dialog=>dialog.accept());await button('Dismiss').click()
  await page.getByText('No current insights for this space.').waitFor()
  await button('Learning paths').click()
  await page.getByLabel('Learning goal').fill('Learn vector calculus')
  await button('Create path').click()
  await button('Start path').click()
  await page.getByRole('checkbox').click()
  await page.getByText('1 of 1 completed').waitFor()
  await button('Review').click()
  await button('understood').click()
  await page.getByText('No memories due for review.').waitFor()
  await button('Explorer').click()
  await page.getByRole('group',{name:'Knowledge graph'}).waitFor()
  await page.setViewportSize({width:375,height:800})
  await button('Overview').click()
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await page.setViewportSize({width:1280,height:850})
  const fatal=[]
  page.on('pageerror',e=>fatal.push(e.message))
  const json=async(path,body)=>{const res=await fetch(api+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
    assert.ok(res.ok);return res.json()}
  const space=await json('/projects',{name:'Field notes'})
  await page.goto(origin+'/memory?project='+space.id)
  await button('Edit project').click()
  await page.getByLabel('Project name',{exact:true}).fill('Field observations')
  await page.getByLabel('Description',{exact:true}).fill('Compare evaluation metrics.')
  await button('Save project').click()
  await page.getByRole('option',{name:'Field observations',exact:true}).first().waitFor({state:'attached'})
  await page.getByLabel('Associate existing memory').selectOption({label:'Vector calculus for optimization'})
  await button('Assign memory').click()
  const row=page.locator('li').filter({hasText:'Vector calculus for optimization'}).first()
  await row.getByRole('button',{name:'Edit',exact:true}).click()
  await page.getByLabel('Memory content').fill('Vector calculus for local optimization')
  await button('Save changes').click()
  await page.reload()
  await page.getByText('Vector calculus for local optimization',{exact:true}).first().waitFor()
  for(const [name,body] of [['Metrics A','Model evaluation uses classification metrics.'],['Metrics B','Model evaluation uses calibration curves.']]){
    const form=new FormData();form.append('file',new Blob([body],{type:'text/plain'}),name+'.txt')
    assert.equal((await fetch(api+'/documents/upload',{method:'POST',body:form})).status,201)
  }
  await page.reload()
  await page.getByText('Add documents',{exact:true}).click()
  await page.getByLabel('Metrics A.txt').check();await page.getByLabel('Metrics B.txt').check()
  await button('Assign selected documents').click()
  await page.getByRole('link',{name:'Metrics A.txt'}).click()
  await page.getByRole('link',{name:'Open original document'}).waitFor()
  assert.equal(await page.getByLabel('Project for Metrics A.txt').inputValue(),space.id)
  await page.goto(origin+'/');await page.getByRole('link',{name:'Metrics A.txt'}).waitFor()
  await page.goto(origin+'/study');await page.getByRole('heading',{name:'Learning paths',exact:true}).waitFor()
  await page.goto(origin+'/chats');await page.getByLabel('Project context').selectOption(space.id)
  await page.getByLabel('Question or instructions').fill('vector calculus')
  await page.getByLabel('Preview retrieval only').check()
  await button('Inspect retrieval').click()
  await page.getByRole('heading',{name:'Ranked memories'}).waitFor()
  await page.getByText('Filters and assembled context').click()
  assert.match(await page.getByRole('region',{name:'Retrieval preview'}).innerText(),/Vector calculus for local optimization/)
  assert.deepEqual(await (await fetch(api+'/conversations')).json(),[])
  await page.goto(origin+'/intelligence');await page.getByLabel('Knowledge space').selectOption(space.id)
  await button('Compare references').first().click()
  await page.getByRole('region',{name:'Reference comparison'}).getByText('Shared concepts').waitFor()
  await button('Learning paths').click()
  await page.getByLabel('Learning goal').fill('Reinforcement learning')
  await button('Create path').click()
  await button('Edit checkpoint').first().click()
  await page.getByLabel('Completion criteria').fill('Label each reward in the example.')
  await button('Save checkpoint').click()
  await page.getByText('Completion · Label each reward in the example.').waitFor()
  await json('/memories',{content:'Review the calibration curve',category:'knowledge',project_id:space.id})
  await button('Refresh insights').click();await button('Review').click();await button('later').click()
  await page.getByText(/Snoozed for 3 days/).waitFor()
  await button('Gaps').click();await page.getByText('Explore coverage by learning domain').click()
  await page.getByLabel('Learning domain').selectOption('Machine learning')
  await page.getByText('Prediction and targets').waitFor()
  await page.setViewportSize({width:375,height:800})
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  assert.deepEqual(fatal,[])
  for(const [file,entry] of [['memory','/memory'],['chat','/chats'],['explorer','/intelligence']]){
    await new Promise((resolve,reject)=>{
      const child=spawn(process.execPath,['tests/'+file+'.mjs'],{stdio:'inherit',windowsHide:true,env:{...process.env,RECALLAI_UI_URL:origin+entry}})
      child.on('error',reject);child.on('exit',code=>code===0?resolve():reject(Error(file+' checks failed: '+code)))
    })
  }
  console.log('Chrome passed dashboard, recommendations, refresh, dismissal, path progress, review, explorer and mobile layout with temporary SQLite.')
} finally {
  server.stdin.end()
  await browser?.close()
  if(frontend)await new Promise(resolve=>frontend.httpServer.close(resolve))
}

