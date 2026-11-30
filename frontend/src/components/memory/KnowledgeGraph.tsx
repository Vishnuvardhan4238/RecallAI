import { useEffect, useMemo, useState } from 'react'
import { ArrowLeft, ChevronLeft, ChevronRight, CircleDot, Network, Search, Telescope } from 'lucide-react'
import { requestJson } from '../../api/client'
import { GraphCanvas, NodeIcon } from './GraphCanvas'
import { GraphDetails } from './GraphDetails'
import { indexGraph, kindName, otherEnd, pageSize, type Edge, type Graph } from './graphLayout'
import '../../styles/explorer.css'

type Props={project:string;query:string;onQuery:(query:string)=>void;category:string}
const empty:Graph={nodes:[],edges:[]}

export function KnowledgeGraph(props:Props){
  return <Explorer key={props.project+'|'+props.category} {...props}/>
}
function Explorer({project,query,onQuery,category}:Props){
  const [graph,setGraph]=useState<Graph|null>(null),[error,setError]=useState('')
  const [opened,setOpened]=useState(Boolean(query)),[retry,setRetry]=useState(0)
  const [full,setFull]=useState(false),[kind,setKind]=useState('all')
  const [picked,pick]=useState(''),[trail,setTrail]=useState<string[]>([]),[edge,setEdge]=useState<Edge|null>(null)
  const [page,setPage]=useState(0),[expanded,expand]=useState(false),[browse,setBrowse]=useState(false)
  useEffect(()=>{
    if(!opened&&!query.trim())return
    setOpened(true)
  },[query,opened])
  useEffect(()=>{
    if(!opened)return
    const c=new AbortController()
    setError('')
    requestJson('/memories/graph?complete=true'+(project?'&project_id='+encodeURIComponent(project):''),
      v=>v as Graph,{signal:c.signal},45000)
      .then(result=>{if(!c.signal.aborted)setGraph(result)}).catch(e=>{if(!c.signal.aborted)setError(e.message)})
    return ()=>c.abort()
  },[project,opened,retry])
  const index=useMemo(()=>indexGraph(graph??empty),[graph])
  const candidates=useMemo(()=>index.ranked.filter(n=>(category==='all'||n.kind!=='memory'||n.detail.category===category)
    &&(kind==='all'||kindName(n)===kind)),[index,category,kind])
  const allowed=useMemo(()=>new Set(candidates.map(n=>n.id)),[candidates])
  const matches=useMemo(()=>{
    const q=query.toLocaleLowerCase().trim()
    if(!q)return candidates
    const score=(s:string)=>s.toLocaleLowerCase()===q?0:s.toLocaleLowerCase().startsWith(q)?1:s.toLocaleLowerCase().includes(q)?2:3
    return candidates.filter(n=>score(n.label)<3||String(n.detail.content??'').toLocaleLowerCase().includes(q))
      .sort((a,b)=>score(a.label)-score(b.label))
  },[query,candidates])
  const active=allowed.has(picked)?picked:query.trim()?matches[0]?.id??'':''
  const node=index.byId.get(active)
  const links=useMemo(()=>(index.adjacent.get(active)??[]).filter(e=>allowed.has(otherEnd(e,active))),[index,active,allowed])
  const neighbors=useMemo(()=>[...new Set(links.map(e=>otherEnd(e,active)))].filter(id=>id!==active),[links,active])
  const ordered=useMemo(()=>index.ordered.filter(n=>allowed.has(n.id)),[index,allowed])
  const perPage=full?pageSize:expanded?8:4
  const pages=Math.max(1,Math.ceil((full?ordered.length:neighbors.length)/perPage))
  const autoPage=full&&active?Math.floor(ordered.findIndex(n=>n.id===active)/pageSize):0
  const selectedPage=Math.min(page<0?Math.max(0,autoPage):page,pages-1)
  const visible=useMemo(()=>{
    const start=selectedPage*perPage
    if(full)return ordered.slice(start,start+perPage)
    return node?[node,...neighbors.slice(start,start+perPage).map(id=>index.byId.get(id)!)]:[]
  },[selectedPage,perPage,full,ordered,node,neighbors,index])
  const visibleEdges=useMemo(()=>{
    const ids=new Set(visible.map(n=>n.id))
    const edges=full?graph?.edges??[]:links
    return edges.filter(e=>ids.has(e.from_id)&&ids.has(e.to_id))
  },[visible,full,graph,links])
  function focus(id:string, inFull=full){
    if(active&&active!==id)setTrail(prev=>[...prev.slice(-29),active])
    pick(id);expand(false);setEdge(null);setBrowse(false)
    setPage(inFull?Math.max(0,Math.floor(ordered.findIndex(n=>n.id===id)/pageSize)):0)
  }
  function resetSelection(){
    pick('');setTrail([]);setEdge(null);setPage(0);expand(false)
  }
  function switchMode(next:boolean){
    setOpened(true);setFull(next);setBrowse(false);setEdge(null)
    setPage(next&&active?Math.max(0,Math.floor(ordered.findIndex(n=>n.id===active)/pageSize)):0)
  }
  function changeQuery(value:string){
    onQuery(value);resetSelection();setBrowse(false)
    setPage(-1)
  }
  const detail=node&&(!full||visible.some(n=>n.id===active))?node:undefined
  const loading=opened&&!graph&&!error
  return <div className="explorer" role="group" aria-label="Knowledge graph">
    <div className="map-bar">
      <label className="map-search"><Search size={17}/><input type="search" aria-label="Find a concept" maxLength={500}
        placeholder="Search concepts, projects and sources" value={query} onChange={e=>changeQuery(e.target.value)}/></label>
      <div className="map-switch" aria-label="Exploration mode">
        <button aria-pressed={!full} onClick={()=>switchMode(false)}><CircleDot/>Focus</button>
        <button aria-pressed={full} onClick={()=>switchMode(true)}><Network/>Full graph</button>
      </div>
      {(full||kind!=='all')&&<label className="map-filter">Node type<select aria-label="Node type" value={kind}
        onChange={e=>{setKind(e.target.value);resetSelection()}}><option value="all">All types</option>
        {[...new Set(index.ranked.map(kindName))].sort().map(k=><option key={k}>{k}</option>)}</select></label>}
    </div>
    {error&&<p role="alert">{error} <button onClick={()=>setRetry(n=>n+1)}>Retry graph</button></p>}
    {loading&&<p role="status">Loading connections…</p>}
    {!error&&!loading&&!full&&!node&&!query.trim()&&<section className="map-intro">
      <span className="map-intro-icon"><Telescope size={31} strokeWidth={1.5}/></span>
      <h3>Explore your connections</h3><p>Search for a concept or select a node to explore its connections.</p>
      {!browse&&<button onClick={()=>{setOpened(true);setBrowse(true)}}>Browse starting points</button>}
    </section>}
    {!loading&&graph&&(browse||Boolean(query.trim()))&&<div className="map-results" aria-label="Matching nodes">
      {matches.slice(0,6).map(n=><button key={n.id} aria-pressed={n.id===active} onClick={()=>focus(n.id)}>
        <NodeIcon node={n}/>{n.label}</button>)}
      {!matches.length&&<p>{query?'No matching nodes in this selection.':'There are no nodes in this space yet.'}</p>}
    </div>}
    {graph&&!loading&&(full||node)&&<>
      <div className="map-navigation">
        {trail.length>0&&<button onClick={()=>{const previous=trail[trail.length-1];focus(previous);setTrail(trail.slice(0,-1))}}><ArrowLeft/>Previous focus</button>}
        {!full&&node&&<><span>{neighbors.length} connected {neighbors.length===1?'node':'nodes'}</span>
          {neighbors.length>4&&<button onClick={()=>{expand(!expanded);setPage(0)}}>{expanded?'Collapse connections':'Expand connections'}</button>}</>}
        {full&&<span>{ordered.length} nodes in this selection</span>}
        {pages>1&&<div className="map-pages"><button aria-label="Previous nodes" disabled={selectedPage===0} onClick={()=>{setPage(selectedPage-1);setEdge(null)}}><ChevronLeft/></button>
          <span>Page {selectedPage+1} of {pages}</span><button aria-label="Next nodes" disabled={selectedPage>=pages-1} onClick={()=>{setPage(selectedPage+1);setEdge(null)}}><ChevronRight/></button></div>}
      </div>
      {visible.length?<GraphCanvas nodes={visible} edges={visibleEdges} selected={detail?.id??''} edge={edge} full={full}
        onSelect={id=>focus(id)} onEdge={e=>{if(!detail||![e.from_id,e.to_id].includes(active))focus(e.to_id);setEdge(e)}}/>:
        <p>No nodes in this selection.</p>}
      {detail&&<>{full&&<button className="map-focus-action" onClick={()=>switchMode(false)}><CircleDot size={16}/> Focus on selected node</button>}
        <GraphDetails key={detail.id} node={detail} links={links} byId={index.byId} selectedEdge={edge} onFocus={id=>focus(id)}/></>}
    </>}
  </div>
}

