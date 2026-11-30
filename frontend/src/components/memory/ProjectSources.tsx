import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listDocuments, type DocumentRecord } from '../../api/documents'
import { requestJson } from '../../api/client'

export function ProjectSources({project}:{project:string}){
  const [docs,setDocs]=useState<DocumentRecord[]>([]),[ids,setIds]=useState<string[]>([])
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[revision,reload]=useState(0)
  useEffect(()=>{const c=new AbortController();setIds([]);setError('')
    listDocuments(c.signal).then(d=>{if(!c.signal.aborted)setDocs(d)}).catch(e=>{if(!c.signal.aborted)setError(e.message)})
    return ()=>c.abort()},[project,revision])
  return <section id="project-documents"><h3>Project documents</h3>{docs.filter(d=>d.project_id===project).map(d=>
    <p key={d.id}><Link to={'/library?document='+d.id}>{d.original_filename}</Link></p>)}
    <details><summary>Add documents</summary><form onSubmit={async e=>{e.preventDefault();setBusy(true);setError('')
      try{await requestJson('/projects/'+project+'/documents',v=>v,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({document_ids:ids})});reload(n=>n+1)}
      catch(e){setError((e as Error).message)}finally{setBusy(false)}}}>
      {docs.filter(d=>d.project_id!==project).map(d=><label key={d.id}><input type="checkbox" checked={ids.includes(d.id)} onChange={e=>
        setIds(e.target.checked?[...ids,d.id]:ids.filter(id=>id!==d.id))}/>{d.original_filename}{d.project_id?' (moves from another project)':''}</label>)}
      <button disabled={!ids.length||busy}>Assign selected documents</button> <Link to="/library">Open library</Link></form></details>
    {error&&<p role="alert">{error}</p>}</section>
}

