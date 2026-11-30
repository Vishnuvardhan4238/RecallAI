import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { requestJson } from '../api/client'
import { CheckpointEditor, Comparison, Coverage, Evidence, ReviewHistory, SourceLink, type Step, type Source } from '../components/memory/IntelligencePanels'
import { TextForm } from '../components/memory/MemoryForms'
import { KnowledgeGraph } from '../components/memory/KnowledgeGraph'
import '../styles/memory.css'
import '../styles/insights.css'

type Card = {id:string; category:string; title:string; description:string; confidence:string; importance:number; sources:Source[]; action:string}
type Path = {id:string; goal:string; steps:Step[]; started:boolean}
type Controls = {proactive:boolean; recommendations:boolean; learning:boolean; personalized:boolean; review_days:number}
type Board = {status:string; insights:Card[]; recommendations:Card[]; project_insights:Card[]; gaps:Card[]; paths:Path[]; review:{id:string;content:string;due:string|null;last_review:string|null}[];controls:Controls}
type Space = {id:string; name:string}
const call = <T,>(path:string,method='GET',body?:unknown,signal?:AbortSignal) =>
  requestJson(path,value=>value as T,{method,signal,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined},30000)

export function InsightsPage({initialTab='Overview'}:{initialTab?:string}){
  const [spaces,setSpaces]=useState<Space[]>([]),[project,setProject]=useState('')
  const [board,setBoard]=useState<Board|null>(null),[tab,setTab]=useState(initialTab)
  const [error,setError]=useState(''),[busy,setBusy]=useState(false),[revision,reload]=useState(0)
  const [goal,setGoal]=useState(''),[explore,setExplore]=useState(''),[later,setLater]=useState(3)
  const [comparison,setComparison]=useState(''),[editor,setEditor]=useState(''),[rename,setRename]=useState('')
  const scope=project?'?project_id='+encodeURIComponent(project):''
  useEffect(()=>{call<Space[]>('/projects').then(setSpaces).catch(e=>setError(e.message))},[])
  useEffect(()=>{
    const controller=new AbortController()
    let timer:ReturnType<typeof setTimeout>
    let polls=0
    async function load(){
      try {
        const data=await call<Board>('/intelligence/dashboard'+scope,'GET',undefined,controller.signal)
        if(controller.signal.aborted)return
        setBoard(data)
        if(data.status==='processing'){
          if(polls++<5)timer=setTimeout(load,700*polls)
          else setError('Insights are still processing. Use Refresh insights to check again.')
        }
      }catch(e){if(!controller.signal.aborted)setError((e as Error).message)}
    }
    void load()
    return ()=>{controller.abort();clearTimeout(timer)}
  },[scope,revision])
  async function act(path:string,method:string,body?:unknown){
    setBusy(true);setError('')
    try{await call('/intelligence/'+path,method,body);reload(n=>n+1);return true}
    catch(e){setError((e as Error).message);return false}finally{setBusy(false)}
  }
  async function create(){
    if(await act('learning-paths','POST',{goal,project_id:project||null}))setGoal('')
  }
  const cards=tab==='Project insights'?board?.project_insights:tab==='Gaps'?board?.gaps:board?.insights
  const recommended=new Set(board?.recommendations.map(c=>c.id))
  return <section className="insight-page"><header><div><h1>Intelligence</h1><p>Explore patterns in your saved work and choose what to revisit.</p></div>
    <label>Knowledge space<select aria-label="Knowledge space" value={project} disabled={busy} onChange={e=>{setProject(e.target.value);setComparison('');setEditor('');setRename('');setBoard(null);setError('')}}>
      <option value="">Workspace</option>{spaces.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label></header>
    <nav aria-label="Intelligence sections">{['Overview','Project insights','Gaps','Learning paths','Review','Explorer','Settings'].map(t=><button aria-pressed={tab===t} onClick={()=>{setTab(t);setComparison('')}} key={t}>{t}</button>)}</nav>
    {error&&<p role="alert">{error}</p>}
    <fieldset disabled={busy}><button className="button button-secondary" onClick={()=>void act('refresh'+scope,'POST')}>Refresh insights</button>
    {!board?(!error&&<p role="status">Loading intelligence…</p>):<>
      {board.status==='processing'&&<p role="status">Updating insights from your sources…</p>}
      {board.status==='refresh_required'&&<p>Refresh to analyze the current sources.</p>}
      {['Overview','Project insights','Gaps'].includes(tab)&&<>
        <h2>{tab==='Overview'?'Today’s insights':tab==='Project insights'?'Project intelligence':'Potential knowledge gaps'}</h2>
        {board.status==='ready'&&!cards?.length&&<p>{tab==='Gaps'?(board.controls.learning?'No repeated unresolved question or recorded prerequisite was found in the sampled sources. Explore coverage below or add a learning goal.':'Learning suggestions are turned off in Settings.'):
          tab==='Project insights'?'Associate documents and memories to identify decisions, open questions and repeated topics in this project.':'No current insights for this space.'}</p>}
        {tab==='Gaps'&&board.controls.learning&&<Coverage project={project}/>}
        {tab==='Project insights'&&<p>{project?<><Link to={'/memory?project='+project+'#project-documents'}>Add documents</Link> · <Link to={'/memory?project='+project+'#associate-memory'}>Associate existing memories</Link> · <Link to={'/memory?project='+project+'#create-memory'}>Create a project memory</Link></>:<Link to="/memory">Manage projects</Link>}</p>}
        {comparison&&<Comparison url={'/intelligence/insights/'+comparison+'/comparison'+scope} onClose={()=>setComparison('')}/>}
        
        <div className="insight-grid">{cards?.slice(0,5).map(c=><article key={c.id}><small>{c.category} · {c.confidence} {recommended.has(c.id)?'· Recommended':''}</small>
          <h3>{c.title}</h3><p>{c.description}</p><details><summary>Supporting sources ({c.sources.length})</summary>{c.sources.map((s,i)=><Evidence key={i} source={s}/>)}</details>
          <div className="actions">{c.category==='reading'||c.category==='project'?<SourceLink source={c.sources[0]}/>:
            <button onClick={()=>{if(['theme','consolidation','progress'].includes(c.category)){setComparison(c.id)}else if(c.category==='gap'){setGoal(c.sources[0].title);setTab('Learning paths')}else if(c.category==='review'){setTab('Review')}else{setExplore(c.sources[0].kind==='memory'?c.sources[0].excerpt.slice(0,50):'');setTab('Explorer')}}}>{c.action}</button>}
          <button onClick={()=>{if(window.confirm('Dismiss this insight from this space?'))void act('insights/'+c.id+scope,'DELETE')}}>Dismiss</button></div></article>)}</div>
        {board.paths.some(p=>p.steps.some(s=>!s.done))&&<button onClick={()=>setTab('Learning paths')}>Continue learning</button>}
      </>}
      {tab==='Learning paths'&&<><h2>Learning paths</h2><form onSubmit={e=>{e.preventDefault();void create()}}><label>Learning goal<input value={goal} onChange={e=>setGoal(e.target.value)} required minLength={3} maxLength={200}/></label><button>Create path</button></form>
        {board.paths.map(p=><article key={p.id}><h3>{p.goal}</h3><p>{p.steps.filter(s=>s.done).length} of {p.steps.length} completed</p>
          {!p.started&&<button onClick={()=>void act('learning-paths/'+p.id,'PATCH',{started:true})}>Start path</button>}
          <ol>{p.steps.map((s,i)=><li key={i}><label><input type="checkbox" checked={s.done} onChange={e=>void act('learning-paths/'+p.id,'PATCH',{step:i,done:e.target.checked})}/>{s.title}</label>
            <p>{s.reason}</p>{s.prerequisite&&<p>Prerequisite · {s.prerequisite}</p>}
            {s.objective&&<p>Objective · {s.objective}</p>}<p>{s.checkpoint}</p><p>{s.practice}</p>{s.criteria&&<p>Completion · {s.criteria}</p>}
            {(s.resources??(s.source?[s.source]:[])).map(r=><p key={r.id}><SourceLink source={r}/></p>)}
            {s.resource_links?.map(url=><p key={url}><a href={url} target="_blank" rel="noreferrer">{url}</a></p>)}
            {editor===p.id+i?<CheckpointEditor step={s} onCancel={()=>setEditor('')} onSave={fields=>act('learning-paths/'+p.id,'PATCH',{step:i,...fields})}/>:
              <button onClick={()=>setEditor(p.id+i)}>Edit checkpoint</button>}</li>)}</ol>
          {rename===p.id?<TextForm label="Rename learning goal" initial={p.goal} max={200} onCancel={()=>setRename('')} onSave={async goal=>{
            if(await act('learning-paths/'+p.id,'PATCH',{goal}))setRename('')}}/>:<button onClick={()=>setRename(p.id)}>Rename</button>}
          <button onClick={()=>{if(confirm('Delete this learning path?'))void act('learning-paths/'+p.id,'DELETE')}}>Delete path</button></article>)}</>}
      {tab==='Review'&&<><h2>Review queue</h2>{!board.review.length?<p>No memories due for review.</p>:<label>Snooze days<input type="number" value={later} min={1} max={90} onChange={e=>setLater(Number(e.target.value))}/></label>}
        {board.review.map(r=><article key={r.id}><Link to={'/memory?memory='+r.id}>{r.content}</Link><p>{r.due?'Due '+r.due:'Ready for first review'}{r.last_review&&' · Last reviewed '+r.last_review}</p><div className="actions">{['understood','difficult','later','remove'].map(o=><button key={o} disabled={o==='later'&&(!Number.isInteger(later)||later<1||later>90)} onClick={()=>{if(o!=='remove'||window.confirm('Remove this memory from the review schedule?'))void act('review','POST',{memory_id:r.id,outcome:o,days:o==='later'?later:3})}}>{o}</button>)}</div></article>)}<ReviewHistory key={scope+revision} scope={scope}/></>}
      {tab==='Explorer'&&<><h2>Knowledge explorer</h2><KnowledgeGraph project={project} query={explore} onQuery={setExplore} category="all"/></>}
      {tab==='Settings'&&<><h2>Intelligence controls</h2>{(['proactive','recommendations','learning','personalized'] as const).map((k,i)=><label key={k}><input type="checkbox" checked={board.controls[k]} onChange={e=>void act('settings','PUT',{...board.controls,[k]:e.target.checked})}/>{['Automatically refresh changed sources','Show recommendations','Suggest learning topics','Use saved learning preferences'][i]}</label>)}
        <label>Days before reviewing an understood memory<select value={board.controls.review_days} onChange={e=>void act('settings','PUT',{...board.controls,review_days:Number(e.target.value)})}>{[1,3,7,14,30,60,90].map(n=><option key={n}>{n}</option>)}</select></label><small>Personalization halves the understood interval for pinned or high-importance memories, rounded up to a whole day.</small></>}
    </>}</fieldset></section>
}

