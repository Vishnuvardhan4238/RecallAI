import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { requestJson } from '../../api/client'
import { config } from '../../app/config'

export type Source = {id:string;kind:string;title:string;excerpt:string;date:string;page?:number;chunk?:number;highlight?:string}
export type Step = {title:string;source:Source|null;reason:string;checkpoint:string;practice:string;done:boolean;
  objective?:string;criteria?:string;prerequisite?:string;resource_links?:string[];resources?:Source[]}

export function SourceLink({source}:{source:Source}){
  if(source.kind==='document')return <a href={config.apiBaseUrl+config.apiPrefix+'/documents/'+source.id+'/original'+(source.page?'#page='+source.page:'')} target="_blank" rel="noreferrer">{source.title}</a>
  const path=source.kind==='conversation'?'/chats?conversation=':source.kind==='project'?'/memory?project=':'/memory?memory='
  return <Link to={path+source.id}>{source.title}</Link>
}
export function Evidence({source:s}:{source:Source}){
  const index=s.highlight?s.excerpt.indexOf(s.highlight):-1
  return <blockquote><SourceLink source={s}/><p>{index<0?s.excerpt:<>{s.excerpt.slice(0,index)}<mark>{s.highlight}</mark>{s.excerpt.slice(index+s.highlight!.length)}</>}</p><small>{s.date.slice(0,10)}{s.page?' · Page '+s.page:s.chunk!=null?' · Passage '+(s.chunk+1):''}</small></blockquote>
}

function useRead<T>(url:string){
  const [value,setValue]=useState<T|null>(null),[error,setError]=useState('')
  useEffect(()=>{const c=new AbortController();setValue(null);setError('')
    requestJson(url,v=>v as T,{signal:c.signal}).then(v=>{if(!c.signal.aborted)setValue(v)}).catch(e=>{if(!c.signal.aborted)setError(e.message)})
    return ()=>c.abort()},[url])
  return {value,error}
}

export function Comparison({url,onClose}:{url:string;onClose:()=>void}){
  const {value:r,error}=useRead<{title:string;common:string[];sources:{source:Source;unique:string[];unique_passages:string[]}[];
    relationships:{left:string;right:string;relation:string;evidence:string}[]}>(url)
  return <section aria-label="Reference comparison" className="insight-panel"><button onClick={onClose}>Close comparison</button>
    <h3>{r?.title??'Compare references'}</h3>{error?<p role="alert">{error}</p>:!r?<p role="status">Comparing passages…</p>:<>
      <p><strong>Shared concepts</strong> · {r.common.join(', ')||'No shared topic identified in these excerpts.'}</p>
      {r.sources.map(({source,unique,unique_passages})=><div key={source.id}><Evidence source={source}/><p>Only in this excerpt · {unique.join(', ')||'No distinct topic identified.'}</p>{unique_passages.filter(p=>p!==source.excerpt).map(p=><blockquote key={p}>{p}</blockquote>)}</div>)}
      <h4>Recorded relationships and contradictions</h4>{r.relationships.length?r.relationships.map((l,i)=><p key={i}>{l.left} · {l.relation.replaceAll('_',' ')} · {l.right}. {l.evidence}</p>):<p>No explicit relationship or contradiction is recorded between these sources.</p>}</>}
  </section>
}

export function Coverage({project}:{project:string}){
  const [domain,setDomain]=useState('Reinforcement learning')
  const {value,error}=useRead<{title:string;coverage:string;resources:Source[]}[]>('/intelligence/coverage?domain='+encodeURIComponent(domain)+(project?'&project_id='+project:''))
  return <details><summary>Explore coverage by learning domain</summary><label>Learning domain<select value={domain} onChange={e=>setDomain(e.target.value)}>
    {['Reinforcement learning','Machine learning','Software architecture'].map(d=><option key={d}>{d}</option>)}</select></label>
    <p>Coverage describes sampled saved passages. It does not measure mastery.</p>{error?<p role="alert">{error}</p>:!value?<p>Checking sources…</p>:
      <ul>{value.map(s=><li key={s.title}><strong>{s.title}</strong> · {s.coverage} {s.resources.map(r=><span key={r.id}> · <SourceLink source={r}/></span>)}</li>)}</ul>}</details>
}

export function CheckpointEditor({step,onSave,onCancel}:{step:Step;onSave:(v:Partial<Step>)=>Promise<boolean>;onCancel:()=>void}){
  const [v,set]=useState({title:step.title,reason:step.reason,objective:step.objective??step.checkpoint,
    checkpoint:step.checkpoint,practice:step.practice,criteria:step.criteria??'',links:step.resource_links?.join('\n')??''})
  const [error,setError]=useState('')
  return <form aria-label="Checkpoint editor" onSubmit={async e=>{e.preventDefault()
    const {links,...fields}=v, urls=links.split('\n').map(s=>s.trim()).filter(Boolean)
    if(urls.length>5||urls.some(s=>{try{return !['http:','https:'].includes(new URL(s).protocol)}catch{return true}})){
      setError('Enter up to five HTTP or HTTPS resource URLs, one per line.');return}
    if(await onSave({...fields,resource_links:urls}))onCancel()}}>
    {([['title','Checkpoint title'],['reason','Description'],['objective','Learning objective'],['checkpoint','Review checkpoint'],
       ['practice','Question or exercise'],['criteria','Completion criteria'],['links','Resource links (one per line)']] as const).map(([k,label])=>
      <label key={k}>{label}<textarea value={v[k]} required={k!=='links'} minLength={k==='checkpoint'?3:2} maxLength={k==='links'?8000:k==='title'?160:500}
        onChange={e=>set({...v,[k]:e.target.value})}/></label>)}
    {error&&<p role="alert">{error}</p>}<button>Save checkpoint</button> <button type="button" onClick={onCancel}>Cancel</button></form>
}

export function ReviewHistory({scope}:{scope:string}){
  const [page,setPage]=useState(0),[schedulePage,setSchedulePage]=useState(0)
  const schedule=useRead<{memory_id:string;content:string;due:string|null;last_review:string|null;removed:boolean}[]>(
    '/intelligence/review-schedule'+(scope?scope+'&':'?')+'offset='+schedulePage*30+'&limit=30')
  const {value,error}=useRead<{memory_id:string;content:string;recorded_at:string;outcome:string;interval_days:number|null;next_due:string|null;last_review:string|null}[]>(
    '/intelligence/review-history'+(scope?scope+'&':'?')+'offset='+page*30+'&limit=30')
  return <section><details><summary>Current review schedule</summary>{schedule.error?<p role="alert">{schedule.error}</p>:!schedule.value?<p>Loading schedule…</p>:<>
    {!schedule.value.length&&<p>No scheduled memories on this page.</p>}
    {schedule.value.map(r=><p key={r.memory_id}><Link to={'/memory?memory='+r.memory_id}>{r.content}</Link> · {r.removed?'Removed from scheduling':'Next review '+r.due}{r.last_review&&' · Last reviewed '+r.last_review}</p>)}
    {schedulePage>0&&<button onClick={()=>setSchedulePage(p=>p-1)}>Previous schedules</button>}
    {schedule.value.length===30&&<button onClick={()=>setSchedulePage(p=>p+1)}>More schedules</button>}</>}</details>
    <h3>Review history</h3>{error?<p role="alert">{error}</p>:!value?<p>Loading history…</p>:<>
    {!value.length&&<p>No recorded review actions on this page.</p>}{value.map((r,i)=><article key={i}><Link to={'/memory?memory='+r.memory_id}>{r.content}</Link>
    <p>{new Date(r.recorded_at).toLocaleString()} · {r.outcome} · {r.interval_days==null?'Scheduling removed':(r.outcome==='later'?'Snoozed for ':'Interval ')+r.interval_days+' days'}
    {r.next_due&&' · Scheduled for '+r.next_due}</p></article>)}
    {page>0&&<button onClick={()=>setPage(p=>p-1)}>Previous actions</button>}{value.length===30&&<button onClick={()=>setPage(p=>p+1)}>Older actions</button>}</>}</section>
}

