import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { requestJson } from '../api/client'
import { KnowledgeGraph } from '../components/memory/KnowledgeGraph'
import '../styles/memory.css'
import { ProjectEditor, MemoryEditor, TextForm, SourceOrigin, type Memory, type Project } from '../components/memory/MemoryForms'
import { AssociateMemory } from '../components/memory/AssociateMemory'
import { ProjectSources } from '../components/memory/ProjectSources'
const api = <T,>(path:string, method='GET', body?:unknown) => requestJson(path, value=>value as T,
  {method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
export function MemoryPage(){
  const [searchParams] = useSearchParams()
  const focusedMemory = searchParams.get('memory')
  const [items,setItems]=useState<Memory[]>([]),[projects,setProjects]=useState<Project[]>([])
  const [category,setCategory]=useState('knowledge'),[content,setContent]=useState('')
  const [subject,setSubject]=useState(''),[predicate,setPredicate]=useState(''),[object,setObject]=useState('')
  const [conflicts,setConflicts]=useState<Memory[][]>([])
  const [history,setHistory]=useState<Record<string,{content:string;reason:string;created_at:string}[]>>({})
  const [project,setProject]=useState(searchParams.get('project') ?? ''),[query,setQuery]=useState(''),[error,setError]=useState('')
  const [selected,setSelected]=useState(''),[view,setView]=useState<'list'|'graph'>('list')
  const [controls,setControls]=useState({auto_conversations:false,auto_documents:false,retrieval_enabled:true})
  const [editing,setEditing]=useState(''),[newProject,setNewProject]=useState(false),[editingProject,setEditingProject]=useState(false),[contextId,setContextId]=useState('')
  const [creationProject,setCreationProject]=useState(project),[notice,setNotice]=useState(''),[saving,setSaving]=useState(false)
  const [offset,setOffset]=useState(0),[ready,setReady]=useState(false),[hasNext,setHasNext]=useState(false)
  const [revision,reload]=useState(0)
  const listRequest=useRef(0)
  useEffect(()=>{
    let active=true
    Promise.all([api<Project[]>('/projects'),api<typeof controls>('/memories/settings'),api<Memory[][]>('/memory-conflicts')])
      .then(([p,c,f])=>{if(active){setProjects(p);setControls(c);setConflicts(f)}}).catch(e=>{if(active)setError(e.message)})
    return ()=>{active=false}
  },[revision])
  useEffect(()=>{
    const current=++listRequest.current
    setReady(false);setItems([]);setHasNext(false)
    const params=new URLSearchParams({limit:'31',offset:String(offset),query})
    if(project)params.set('project_id',project)
    if(selected)params.set('category',selected)
    const timer=setTimeout(async()=>{
      try{
        const [rows,focus]=await Promise.all([api<Memory[]>('/memories?'+params),
          focusedMemory&&!offset&&!query&&!selected&&!project?api<Memory>('/memories/'+focusedMemory):Promise.resolve(null)])
        if(current!==listRequest.current)return
        const visible=rows.slice(0,30)
        setItems(focus?.id&&!visible.some(m=>m.id===focus.id)?[focus,...visible]:visible)
        setHasNext(rows.length>30);setReady(true)
      }catch(e){if(current===listRequest.current)setError((e as Error).message)}
    },query?150:0)
    return ()=>{clearTimeout(timer);listRequest.current++}
  },[project,selected,query,offset,focusedMemory,revision])
  const filtered=items.filter(m=>(!project||m.project_id===project)&&(!selected||m.category===selected)&&(!query||m.content.toLowerCase().includes(query.toLowerCase())))
  async function run(action:()=>Promise<void>){try{setSaving(true);setError('');setNotice('');await action();reload(n=>n+1);setNotice('Changes saved.')}catch(e){setError((e as Error).message)}finally{setSaving(false)}}
  return <section className="memory-page"><header><h1>Memory</h1><p>Save and inspect knowledge you want RecallAI to use later.</p></header>
    <div className="memory-layout"><aside><h2>Projects</h2><select aria-label="Active project" value={project} onChange={e=>{setProject(e.target.value);setCreationProject(e.target.value);setOffset(0)}}>
      <option value="">All projects</option>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select>
      {newProject?<TextForm label="Project name" onCancel={()=>setNewProject(false)} onSave={name=>run(async()=>{
        const p=await api<Project>('/projects','POST',{name});setProject(p.id);setCreationProject(p.id);setNewProject(false)})}/>:
        <button onClick={()=>setNewProject(true)}>New project</button>}
      {project&&<><ProjectSources key={project} project={project}/><AssociateMemory project={project} disabled={saving}
        onAssign={id=>run(async()=>{await api('/memories/'+id,'PATCH',{project_id:project})})}/></>}
      {project&&<>{editingProject?<ProjectEditor key={project} project={projects.find(p=>p.id===project)} onCancel={()=>setEditingProject(false)}
        onSave={(name,description)=>run(async()=>{await api('/projects/'+project,'PATCH',{name,description});setEditingProject(false)})}/>:
        <button onClick={()=>setEditingProject(true)}>Edit project</button>}</>}
      {project&&<button onClick={()=>void run(async()=>{if(window.confirm('Delete this project?')){await api('/projects/'+project,'DELETE');setProject('');setCreationProject('')}})}>Delete project</button>}
      <h2>Privacy controls</h2>{Object.entries(controls).map(([key,value])=><label key={key}>
        <input type="checkbox" checked={value} onChange={e=>void run(async()=>{await api('/memories/settings','PUT',{...controls,[key]:e.target.checked})})}/>
        {key.replaceAll('_',' ')}</label>)}
    </aside><main><div className="memory-tools">{view==='list'&&<input aria-label="Search memories" placeholder="Search memories" value={query} maxLength={500} onChange={e=>{setOffset(0);setQuery(e.target.value)}}/>}
      <select aria-label="Category filter" value={selected} onChange={e=>{setOffset(0);setSelected(e.target.value)}}><option value="">All categories</option>
        {['episodic','semantic','preference','project','knowledge'].map(c=><option key={c}>{c}</option>)}</select>
      <button onClick={()=>setView(view==='graph'?'list':'graph')}>{view==='graph'?'List view':'Graph view'}</button></div>
      <form onSubmit={e=>{e.preventDefault();void run(async()=>{await api('/memories','POST',{content,category,project_id:creationProject||null,
        subject:subject||null,predicate:predicate||null,object:object||null});setContent('');setSubject('');setPredicate('');setObject('')})}}>
        <label id="create-memory">Save a memory<textarea required minLength={3} maxLength={2000} value={content} onChange={e=>setContent(e.target.value)}/></label>
        <label>Category<select value={category} onChange={e=>setCategory(e.target.value)}>{['knowledge','preference','project','semantic','episodic'].map(c=><option key={c}>{c}</option>)}</select></label>
        <label>Save in project<select value={creationProject} onChange={e=>setCreationProject(e.target.value)}><option value="">Unassigned</option>
          {projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <details><summary>Structured fact for conflict review</summary>
          <label>Subject<input value={subject} onChange={e=>setSubject(e.target.value)} maxLength={160}/></label>
          <label>Relation<input value={predicate} onChange={e=>setPredicate(e.target.value)} maxLength={80}/></label>
          <label>Value<input value={object} onChange={e=>setObject(e.target.value)} maxLength={300}/></label></details>
        <button disabled={saving||content.trim().length<3} className="button button-primary">Save memory</button> <button type="reset" onClick={()=>{setContent('');setSubject('');setObject('');setPredicate('');setCreationProject(project)}}>Cancel</button></form>
      <p role="status">{saving?'Saving…':!ready&&!error?'Loading memories…':notice}</p>{error&&<p role="alert">{error}</p>}
      {conflicts.some(g=>!project||g[0]?.project_id===project)&&<section aria-label="Memory conflicts"><h2>Review conflicting facts</h2>
        {conflicts.filter(g=>!project||g[0]?.project_id===project).map((group,i)=><div className="memory-conflict" key={i}><strong>{group[0].subject} · {group[0].predicate}</strong>
          {group.map(m=><p key={m.id}>{m.object} <small><SourceOrigin kind={m.source_type} id={m.source_id} title={m.sources?.find(s=>s.id===m.source_id)?.title}/> · {projects.find(p=>p.id===m.project_id)?.name??'Unassigned'} · {m.active===false?'Historical':controls.retrieval_enabled?'Retrieval enabled':'Retrieval disabled'} · {new Date(m.created_at).toLocaleDateString()}</small> <button onClick={()=>void run(async()=>{await api('/memory-conflicts/resolve','POST',
            {keep_id:m.id,reason:'changed'})})}>Keep as current</button>
            <button onClick={()=>void run(async()=>{await api('/memory-conflicts/resolve','POST',
            {keep_id:m.id,reason:'incorrect'})})}>Correct earlier error</button>
            <button onClick={()=>setContextId(m.id)}>Different contexts</button></p>)}
          {group.some(m=>m.id===contextId)&&<TextForm label="Context difference" max={1000} onCancel={()=>setContextId('')} onSave={note=>run(async()=>{
            await api('/memory-conflicts/resolve','POST',{keep_id:contextId,reason:'different_context',context_note:note});setContextId('')})}/>}
        </div>)}</section>}
      {ready&&!error&&filtered.length===0&&<p>{project?'No matching memories in this project. Assign an existing memory or save one here.':'No matching memories. Save a memory or adjust your filters.'}</p>}
      <p>{filtered.length} memories on this page · {filtered.filter(i=>i.pinned).length} pinned</p>
      {view==='graph'?<KnowledgeGraph key={revision} project={project} query={query} onQuery={setQuery} category={selected||'all'}/>:
      <ul>{filtered.map(m=><li key={m.id} id={`memory-${m.id}`} className={m.id===focusedMemory?'focused-memory':''}><strong>{m.category}</strong>
        <p>{m.content}</p><small><SourceOrigin kind={m.source_type} id={m.source_id} title={m.sources?.find(s=>s.id===m.source_id)?.title}/> · {projects.find(p=>p.id===m.project_id)?.name??'Unassigned'} · {m.active===false?'Historical':controls.retrieval_enabled?'Retrieval enabled':'Retrieval disabled'} · {new Date(m.created_at).toLocaleDateString()} · confidence {Math.round(m.confidence*100)}%</small>
        {!!m.sources?.length&&<details><summary>Source evidence</summary>{m.sources.map(s=><blockquote key={s.type+s.id}><SourceOrigin kind={s.type} id={s.id} title={s.title}/> {s.excerpt}</blockquote>)}</details>}
        {editing===m.id&&<MemoryEditor memory={m} projects={projects} onCancel={()=>setEditing('')} onSave={patch=>run(async()=>{
          await api('/memories/'+m.id,'PATCH',patch);setEditing('')})}/>}
        <div><button onClick={()=>void api<{content:string;reason:string;created_at:string}[]>('/memories/'+m.id+'/history')
          .then(rows=>setHistory(current=>({...current,[m.id]:rows}))).catch(e=>setError(e.message))}>History</button>
        <button onClick={()=>void run(async()=>{await api('/memories/'+m.id,'PATCH',{pinned:!m.pinned})})}>{m.pinned?'Unpin':'Pin'}</button>
        <button onClick={()=>setEditing(m.id)}>Edit</button>
        <button onClick={()=>void run(async()=>{if(window.confirm('Delete this memory?'))await api('/memories/'+m.id,'DELETE')})}>Delete</button></div>
        {history[m.id]&&<section><h3>Previous versions</h3>{history[m.id].length===0?<p>No changes recorded.</p>:
          <ul>{history[m.id].map((revision,i)=><li key={i}>{revision.content} · {revision.reason} · {new Date(revision.created_at).toLocaleDateString()}</li>)}</ul>}</section>}
      </li>)}</ul>}
      {view==='list'&&<div className="memory-tools">{offset>0&&<button onClick={()=>setOffset(n=>n-30)}>Previous memories</button>}
        {hasNext&&<button onClick={()=>setOffset(n=>n+30)}>Next memories</button>}</div>}</main></div></section>
}
