import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'

const browser=await chromium.launch({channel:'chrome',headless:true})
const center='Reinforcement learning'
const long='Policy evaluation and improvement across heterogeneous environments with delayed feedback and constrained actions'
const graph={
  nodes:[
    {id:'center',kind:'concept',label:center,detail:{content:center}},
    {id:'paper',kind:'document',label:long,detail:{project_id:'project'}},
    {id:'project',kind:'project',label:'Research notebook',detail:{content:'An isolated project'}},
    {id:'fact',kind:'memory',label:'Evaluation metric',detail:{subject:'Policy',predicate:'uses',object:'Return',
      category:'semantic',content:'Policy uses return.',sources:[{type:'document',id:'paper',title:long,excerpt:'Evaluation passage.'}]}},
    ...Array.from({length:9},(_,i)=>({id:'n'+i,kind:'concept',label:'Concept '+i,detail:{}})),
    {id:'isolated',kind:'conversation',label:'Unrelated conversation',detail:{}}
  ],
  edges:[
    {from_id:'center',to_id:'paper',relation:'derived_from',evidence:'Exact source passage.',inferred:false},
    {from_id:'project',to_id:'paper',relation:'contains',evidence:null,inferred:false},
    {from_id:'center',to_id:'fact',relation:'explains',evidence:'A recorded explanation.',inferred:false},
    ...Array.from({length:9},(_,i)=>({from_id:'center',to_id:'n'+i,relation:'related_to',evidence:null,inferred:false}))
  ]
}
try {
  const page=await browser.newPage({viewport:{width:1380,height:940}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  let graphRequests=0
  let failNextGraph=false
  await page.route('**/api/v1/**',async route=>{
    const path=new URL(route.request().url()).pathname
    if(path.endsWith('/memories/graph')){
      graphRequests++
      if(failNextGraph){
        failNextGraph=false
        return route.fulfill({status:503,json:{error:{message:'Graph temporarily unavailable.'}}})
      }
      return route.fulfill({json:graph})
    }
    if(path.endsWith('/documents'))return route.fulfill({json:[{id:'paper',original_filename:long+'.pdf',
      project_id:'project',file_extension:'pdf',file_size:4096,status:'pending',created_at:'2026-01-02T12:00:00Z'}]})
    if(path.endsWith('/intelligence/dashboard'))return route.fulfill({json:{status:'ready',controls:{},insights:[],review:[],paths:[],recommendations:[],gaps:[],project_insights:[]}})
    return route.fulfill({json:path.endsWith('/health/live')?{status:'ok',application:'RecallAI',version:'0.1.0'}:[]})
  })
  await page.goto(process.env.RECALLAI_UI_URL || 'http://127.0.0.1:5173/intelligence')
  const button=name=>page.getByRole('button',{name,exact:true})
  await button('Explorer').click()
  await page.getByText('Search for a concept or select a node to explore its connections.').waitFor()
  assert.equal(await page.locator('[data-node]').count(),0)
  assert.equal(graphRequests,0)
  const search=page.getByLabel('Find a concept')
  await search.fill(center)
  const detail=page.getByRole('complementary',{name:'Node details'})
  await detail.getByRole('heading',{name:center,exact:true}).waitFor()
  assert.equal(await page.locator('[data-node]').count(),5)
  assert.equal(await page.locator('[data-node="isolated"],[data-node="project"]').count(),0)
  assert.equal(await page.locator('.map-edge').count(),4)
  assert.ok(await page.locator('.map-line').evaluateAll(paths=>paths.every(path=>{
    const marker=path.getAttribute('marker-end')
    return marker?.startsWith('url(#')&&document.getElementById(marker.slice(5,-1))?.localName==='marker'
  })))
  const matchContrast=await button(center).evaluate(el=>{
    const luminance=color=>{
      const [r,g,b]=color.match(/[\d.]+/g).slice(0,3).map(value=>{
        const channel=Number(value)/255
        return channel<=0.04045?channel/12.92:((channel+0.055)/1.055)**2.4
      })
      return r*0.2126+g*0.7152+b*0.0722
    }
    const {color,backgroundColor}=getComputedStyle(el)
    const [lighter,darker]=[luminance(color),luminance(backgroundColor)].sort((a,b)=>b-a)
    return (lighter+0.05)/(darker+0.05)
  })
  assert.ok(matchContrast>=4.5,'Selected search text should remain readable on the Intelligence page')
  const node=id=>page.locator('[data-node="'+id+'"]')
  assert.equal(await node('paper').locator('strong').innerText(),long)
  assert.equal(await node('paper').getAttribute('title'),long)
  await page.getByRole('button',{name:'derived from relationship'}).focus()
  await page.keyboard.press('Enter')
  await page.getByLabel('Relationship detail').getByText('Exact source passage.').waitFor()
  async function geometry(){
    const boxes=await page.locator('[data-node]').evaluateAll(els=>els.map(el=>{
      const r=el.getBoundingClientRect(), title=el.querySelector('strong')
      return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,readable:title.scrollWidth<=title.clientWidth+1, font:parseFloat(getComputedStyle(title).fontSize)}
    }))
    for(let i=0;i<boxes.length;i++){
      assert.ok(boxes[i].readable && boxes[i].font>=14)
      for(const b of boxes.slice(i+1)) assert.ok(boxes[i].right<=b.left+1||b.right<=boxes[i].left+1||boxes[i].bottom<=b.top+1||b.bottom<=boxes[i].top+1)
    }
  }
  await geometry()
  if(process.env.RECALLAI_EXPLORER_SCREENSHOT)await page.locator('.explorer').screenshot({path:process.env.RECALLAI_EXPLORER_SCREENSHOT})
  await button('Expand connections').click();assert.equal(await page.locator('[data-node]').count(),9)
  await button('Next nodes').click();await node('n8').waitFor()
  await button('Previous nodes').click();await button('Collapse connections').click()
  assert.equal(await page.locator('[data-node]').count(),5)
  await node('paper').click();await detail.getByRole('heading',{name:long,exact:true}).waitFor()
  await node('project').waitFor()
  assert.equal(await detail.getByRole('link',{name:'Open document'}).getAttribute('href'),'/library?document=paper')
  await button('Previous focus').click();await detail.getByRole('heading',{name:center,exact:true}).waitFor()
  await node('fact').click();await detail.getByText('Policy uses return.').waitFor()
  await detail.locator('summary').click();await detail.getByRole('link',{name:long}).waitFor()
  await button('Full graph').click()
  await search.fill('Unrelated conversation');await node('isolated').waitFor()
  assert.equal(await button('Full graph').getAttribute('aria-pressed'),'true')
  assert.ok(await page.locator('.is-dim').count()>0)
  await search.fill('');await page.getByLabel('Node type').selectOption('document')
  assert.equal(await page.locator('[data-node]').count(),1)
  await node('paper').click();await button('Focus on selected node').click()
  await page.getByLabel('Node type').selectOption('all');await search.fill(center)
  await node('center').waitFor()
  await button('Zoom in').click();assert.equal(await page.getByLabel('Zoom level').innerText(),'115%')
  await button('Zoom out').click();await button('Zoom to fit').click();await button('Zoom to node').click()
  await button('Zoom in').click()
  const viewport=page.getByRole('region',{name:'Graph canvas'})
  await viewport.scrollIntoViewIfNeeded()
  const drag=await viewport.evaluate(el=>{
    const bounds=el.getBoundingClientRect()
    const range=el.scrollWidth-el.clientWidth
    if(range<60)return null
    const delta=el.scrollLeft>range/2?50:-50
    for(let y=bounds.top+12;y<bounds.bottom-12;y+=16){
      for(let x=bounds.left+65;x<bounds.right-65;x+=24){
        const target=document.elementFromPoint(x,y)
        if(target&&el.contains(target)&&!target.closest('button,.map-edge'))return {x,y,delta,left:el.scrollLeft}
      }
    }
    return null
  })
  assert.ok(drag,'The zoomed canvas should have draggable space')
  await page.mouse.move(drag.x,drag.y);await page.mouse.down()
  await page.mouse.move(drag.x+drag.delta,drag.y,{steps:6});await page.mouse.up()
  assert.ok(Math.abs(await viewport.evaluate(el=>el.scrollLeft)-drag.left)>25,'Dragging should pan the canvas')
  await button('Reset view').click();assert.equal(await page.getByLabel('Zoom level').innerText(),'100%')
  for(const width of [900,375]){
    await page.setViewportSize({width,height:820})
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    await geometry();assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    await node('paper').click();await detail.getByRole('heading',{name:long,exact:true}).waitFor()
    await button('Previous focus').click()
  }
  assert.equal(graphRequests,1)
  await node('paper').click()
  await detail.getByRole('link',{name:'Open document'}).click()
  await page.waitForURL(url=>url.pathname==='/library'&&url.searchParams.get('document')==='paper')
  await page.locator('.document-row').getByText(long+'.pdf',{exact:true}).waitFor()
  assert.match(await page.getByRole('link',{name:'Open original document'}).getAttribute('href'),/\/documents\/paper\/original$/)
  await page.goto(process.env.RECALLAI_UI_URL || 'http://127.0.0.1:5173/intelligence')
  await button('Explorer').click()
  failNextGraph=true
  await button('Browse starting points').click()
  await page.getByRole('alert').filter({hasText:'Graph temporarily unavailable.'}).waitFor()
  await button('Retry graph').click()
  await button(center).click()
  await detail.getByRole('heading',{name:center,exact:true}).waitFor()
  assert.equal(graphRequests,3)
  assert.deepEqual(errors,[])
  console.log('Explorer passed focus, navigation, direct-edge provenance, expansion, full graph, filters, labels, collisions, pan, zoom, source navigation, recovery and responsive checks.')
} finally {await browser.close()}

