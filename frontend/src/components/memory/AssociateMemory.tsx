import { useEffect, useState } from 'react'
import { requestJson } from '../../api/client'
import type { Memory } from './MemoryForms'

export function AssociateMemory({project,onAssign,disabled}:{project:string;onAssign:(id:string)=>Promise<void>;disabled:boolean}){
  const [rows,setRows]=useState<Memory[]>([]),[query,setQuery]=useState(''),[id,setId]=useState('')
  const [offset,setOffset]=useState(0),[error,setError]=useState(''),[version,reload]=useState(0)
  useEffect(()=>{const c=new AbortController();setRows([]);setId('');setError('')
    const params=new URLSearchParams({outside_project:project,query,offset:String(offset),limit:'30'})
    const timer=setTimeout(()=>requestJson('/memories?'+params,v=>v as Memory[],{signal:c.signal})
      .then(items=>{if(!c.signal.aborted)setRows(items.filter(m=>m.project_id!==project))}).catch(e=>{if(!c.signal.aborted)setError(e.message)}),150)
    return ()=>{clearTimeout(timer);c.abort()}},[project,query,offset,version])
  return <section id="associate-memory"><label>Find a memory to assign<input value={query} maxLength={500} onChange={e=>{setQuery(e.target.value);setOffset(0)}}/></label>
    <label>Associate existing memory<select value={id} onChange={e=>setId(e.target.value)}><option value="">Choose memory</option>
      {rows.map(m=><option key={m.id} value={m.id}>{m.content}</option>)}</select></label>
    <button disabled={!id||disabled} onClick={async()=>{await onAssign(id);reload(n=>n+1)}}>Assign memory</button>
    {offset>0&&<button onClick={()=>setOffset(n=>n-30)}>Previous choices</button>}{rows.length===30&&<button onClick={()=>setOffset(n=>n+30)}>More choices</button>}
    {error&&<p role="alert">{error}</p>}</section>
}

