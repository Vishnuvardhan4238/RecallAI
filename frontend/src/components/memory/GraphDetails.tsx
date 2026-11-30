import { useEffect, useState } from 'react'
import { requestJson } from '../../api/client'
import { SourceOrigin } from './MemoryForms'
import { kindName, otherEnd, relationName, type Edge, type GraphNode } from './graphLayout'

function Passage({node}:{node:GraphNode}){
  const [text,setText]=useState(''),[error,setError]=useState('')
  useEffect(()=>{
    if(node.detail.content)return
    const controller=new AbortController()
    requestJson('/documents/'+node.detail.document_id+'/chunks?offset='+node.detail.position+'&limit=1',
      v=>v as {chunk_id:string;excerpt:string}[],{signal:controller.signal})
      .then(rows=>{if(controller.signal.aborted)return
        if(rows[0]?.chunk_id!==node.id)setError('This passage changed during re-indexing. Reopen the explorer to refresh it.')
        else setText(rows[0].excerpt)})
      .catch(e=>{if(!controller.signal.aborted)setError(e.message)})
    return ()=>controller.abort()
  },[node])
  return error?<p role="alert">{error}</p>:<blockquote>{String(node.detail.content||text||'Loading passage…')}</blockquote>
}
type Props={node:GraphNode;byId:Map<string,GraphNode>;links:Edge[];selectedEdge:Edge|null;onFocus:(id:string)=>void}
export function GraphDetails({node,byId,links,selectedEdge,onFocus}:Props){
  const d=node.detail
  const [more,setMore]=useState(8)
  const usableSource=['memory','project','conversation','document','passage'].includes(node.kind)
  return <aside className="map-detail" aria-label="Node details">
    <div className="map-detail-heading"><div><small>{kindName(node)}</small><h3>{node.label}</h3></div>
      {usableSource&&<SourceOrigin kind={node.kind==='passage'?'document':node.kind} id={String(d.document_id??node.id)}/>}</div>
    {node.kind==='passage'?<Passage key={node.id} node={node}/>:d.content!=null&&d.content!==node.label&&<p>{String(d.content)}</p>}
    {d.subject!=null&&d.predicate!=null&&d.object!=null&&<p className="map-fact">{String(d.subject)} <em>{String(d.predicate)}</em> {String(d.object)}</p>}
    <dl>{['category','project_id','source_type','page','confidence','importance','created_at','status','pinned'].filter(k=>d[k]!=null).map(k=>
      <div key={k}><dt>{k==='project_id'?'Project':k.replaceAll('_',' ')}</dt><dd>{k==='project_id'?byId.get(String(d[k]))?.label??'Associated project':
        k==='created_at'?new Date(String(d[k])).toLocaleDateString():typeof d[k]==='number'&&['confidence','importance'].includes(k)?Math.round(Number(d[k])*100)+'%':String(d[k])}</dd></div>)}</dl>
    {Array.isArray(d.sources)&&d.sources.length>0&&<details><summary>Source evidence ({d.sources.length})</summary>
      {d.sources.map((s,i)=><blockquote key={i}><SourceOrigin kind={s.type} id={s.id} title={s.title}/> {s.excerpt}</blockquote>)}</details>}
    {selectedEdge&&<section className="map-evidence" aria-label="Relationship detail">
      <h4>{byId.get(selectedEdge.from_id)?.label} → {relationName(selectedEdge)} → {byId.get(selectedEdge.to_id)?.label}</h4>
      <p>{selectedEdge.evidence || 'Recorded association'}</p>{selectedEdge.inferred&&<small>Inferred relationship</small>}</section>}
    <h4>Relationships</h4>{!links.length&&<p>No recorded connections for this node in this space.</p>}
    <div className="map-related">{links.slice(0,more).map((e,i)=>{const id=otherEnd(e,node.id),n=byId.get(id)
      return n&&<button key={i} onClick={()=>onFocus(id)}><small>{e.from_id===node.id?'→':'←'} {relationName(e)}</small>{n.label}</button>})}</div>
    {links.length>more&&<button onClick={()=>setMore(n=>n+16)}>Show more relationships</button>}
  </aside>
}

