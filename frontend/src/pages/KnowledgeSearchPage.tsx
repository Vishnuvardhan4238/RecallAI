import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { requestJson } from '../api/client'
import { config } from '../app/config'
import '../styles/intelligence.css'
type Result = {kind:string;id:string;title:string;preview:string;score:number;page?:number}
export function KnowledgeSearchPage(){
  const [query,setQuery]=useState(''),[results,setResults]=useState<Result[]>([])
  const [filter,setFilter]=useState('all'),[error,setError]=useState(''),[busy,setBusy]=useState(false)
  const [projects,setProjects]=useState<{id:string;name:string}[]>([]),[project,setProject]=useState('')
  useEffect(()=>{requestJson('/projects',v=>v as typeof projects).then(setProjects).catch(e=>setError(e.message))},[])
  async function search(){
    setBusy(true);setError('')
    try{setResults(await requestJson('/knowledge/search',v=>v as Result[],{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({query,project_id:project||null,
        kinds:filter==='all'?['memory','document','conversation','project']:[filter]})},120000))}
    catch(e){setError((e as Error).message)}finally{setBusy(false)}
  }
  return <section className="documents-page intelligence-page"><h1>Knowledge Search</h1>
    <p>Find passages, memories, conversations and projects.</p>
    <form onSubmit={e=>{e.preventDefault();void search()}}>
      <label>Search<input required minLength={2} value={query} onChange={e=>setQuery(e.target.value)}/></label>
      <label>Source type<select value={filter} onChange={e=>setFilter(e.target.value)}>
        {['all','document','memory','conversation','project'].map(k=><option key={k}>{k}</option>)}</select></label>
      <label>Project<select value={project} onChange={e=>setProject(e.target.value)}>
        <option value="">All projects</option>{projects.map(p=><option value={p.id} key={p.id}>{p.name}</option>)}</select></label>
      <button className="button button-primary" disabled={busy}>{busy?'Searching…':'Search'}</button></form>
    {error&&<p role="alert">{error}</p>}
    <ul className="document-list">{results.map((r,i)=><li className="document-row" key={r.kind+r.id+i}>
      <div><strong>{r.kind} · {r.title}{r.page?' · page '+r.page:''}</strong><p>{r.preview}</p>
        {r.kind==='document' ? <a href={`${config.apiBaseUrl}${config.apiPrefix}/documents/${r.id}/original${r.page?`#page=${r.page}`:''}`}
          target="_blank" rel="noreferrer">Open document</a> :
          <Link to={r.kind==='conversation'?`/chats?conversation=${r.id}`:
            r.kind==='project'?`/memory?project=${r.id}`:`/memory?memory=${r.id}`}>
            Open {r.kind}</Link>}</div></li>)}</ul>
    {!busy&&!error&&!results.length&&<p>No results yet.</p>}</section>
}
