import { useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { BookOpen, Crosshair, FileText, Focus, Folder, GitBranch, Lightbulb, Maximize, MessageSquare, Minus, Plus, RotateCcw } from 'lucide-react'
import { arrange, kindName, relationName, wire, type Edge, type GraphNode } from './graphLayout'

const glyphs = {project:Folder,document:FileText,passage:BookOpen,conversation:MessageSquare,concept:Lightbulb,
  'structured fact':GitBranch,'learning path':BookOpen,'learning topic':BookOpen}
export function NodeIcon({node}:{node:GraphNode}) {
  const Icon=glyphs[kindName(node) as keyof typeof glyphs]??GitBranch
  return <Icon size={15} aria-hidden="true"/>
}

type Props = {
  nodes:GraphNode[]; edges:Edge[]; selected:string; edge:Edge|null; full:boolean
  onSelect:(id:string)=>void; onEdge:(e:Edge)=>void
}
export function GraphCanvas({nodes,edges,selected,edge,full,onSelect,onEdge}:Props) {
  const frame=useRef<HTMLDivElement>(null), plane=useRef<HTMLDivElement>(null)
  const [width,setWidth]=useState(780),[heights,setHeights]=useState<Record<string,number>>({})
  const [scale,setScale]=useState(1)
  const [centerTick,center]=useState(0)
  const drag=useRef<{x:number;y:number;left:number;top:number}|null>(null)
  const marker=useId().replace(/[^a-zA-Z0-9_-]/g,'')
  const layout=useMemo(()=>arrange(nodes,selected,full,width,heights),[nodes,selected,full,width,heights])
  useLayoutEffect(()=>{
    if(!frame.current||!plane.current)return
    const viewport=frame.current
    const measure=()=>{
      setWidth(Math.max(250,viewport.clientWidth))
      const next:Record<string,number>={}
      plane.current?.querySelectorAll<HTMLButtonElement>('[data-node]').forEach(n=>{next[n.dataset.node!]=n.offsetHeight})
      setHeights(old=>Object.keys(old).length===Object.keys(next).length&&Object.keys(next).every(id=>next[id]===old[id])?old:next)
    }
    const observer=new ResizeObserver(measure)
    observer.observe(viewport)
    plane.current.querySelectorAll('[data-node]').forEach(n=>observer.observe(n))
    measure()
    return ()=>observer.disconnect()
  },[nodes])
  useLayoutEffect(()=>{
    const el=frame.current, b=layout.boxes.get(selected)
    if(!el)return
    if(b) el.scrollTo({left:(b.x+b.w/2)*scale-el.clientWidth/2,top:(b.y+b.h/2)*scale-el.clientHeight/2})
    else el.scrollTo({left:0,top:0})
  },[selected,scale,layout,centerTick])
  const contacts=new Set(edges.filter(e=>e.from_id===selected||e.to_id===selected).flatMap(e=>[e.from_id,e.to_id]))
  return <div className="map-surface">
    <div className="map-viewport" ref={frame} role="region" aria-label="Graph canvas" tabIndex={0}
      onPointerDown={e=>{
        if(e.pointerType!=='mouse'||(e.target as Element).closest('button,.map-edge'))return
        drag.current={x:e.clientX,y:e.clientY,left:e.currentTarget.scrollLeft,top:e.currentTarget.scrollTop}
        e.currentTarget.setPointerCapture(e.pointerId)
      }}
      onPointerMove={e=>{if(drag.current){e.currentTarget.scrollLeft=drag.current.left+drag.current.x-e.clientX;e.currentTarget.scrollTop=drag.current.top+drag.current.y-e.clientY}}}
      onLostPointerCapture={()=>{drag.current=null}} onPointerUp={()=>{drag.current=null}}>
      <div className="map-scroll-area" style={{width:layout.width*scale,height:layout.height*scale}}>
        <div className="map-plane" ref={plane} style={{width:layout.width,height:layout.height,transform:'scale('+scale+')'}}>
          <svg width={layout.width} height={layout.height} className="map-wires" aria-label="Directed relationships">
            <defs>{['normal','active'].map(state=><marker key={state} id={marker+state} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M1,1 L9,5 L1,9 z" fill={state==='active'?'#276247':'#91a99b'}/></marker>)}</defs>
            {edges.map((e,i)=>{
              const a=layout.boxes.get(e.from_id),b=layout.boxes.get(e.to_id)
              if(!a||!b)return null
              const related=e.from_id===selected||e.to_id===selected
              const path=wire(a,b,i,!full),label=relationName(e)
              return <g key={e.from_id+':'+e.to_id+':'+e.relation} className="map-edge" role="button" tabIndex={0}
                aria-label={label+' relationship'} onClick={()=>onEdge(e)} onKeyDown={k=>{if(['Enter',' '].includes(k.key)){k.preventDefault();onEdge(e)}}}>
                <title>{label}{e.evidence?' · '+e.evidence:''}</title>
                <path d={path} fill="none" stroke="transparent" strokeWidth="13"/>
                <path d={path} className="map-line" fill="none" opacity={full && selected && !related ? 0.25 : 1} stroke={related?'#397759':'#9ab0a1'}
                  strokeWidth={edge===e?3:related?2:1.35} strokeDasharray={e.inferred?'5 4':undefined} markerEnd={'url(#'+marker+(related?'active':'normal')+')'}/>
              </g>})}
          </svg>
          {nodes.map(n=>{
            const b=layout.boxes.get(n.id)!,active=n.id===selected
            const connection=edges.find(e=>(e.from_id===n.id&&e.to_id===selected)||(e.to_id===n.id&&e.from_id===selected))
            return <button type="button" key={n.id} className={'map-node'+(active?' is-focus':'')+(full&&selected&&!contacts.has(n.id)&&!active?' is-dim':'')}
              data-node={n.id} data-kind={kindName(n)} aria-pressed={active} aria-label={'Open '+kindName(n)+' '+n.label}
              title={n.label} onClick={()=>onSelect(n.id)} style={{left:b.x,top:b.y,width:b.w}}>
              <span className="map-node-kind"><NodeIcon node={n}/>{kindName(n)}{active&&<Focus size={13}/>}</span>
              <strong>{n.label}</strong>{!active&&connection&&<small>{connection.from_id===selected?'→':'←'} {relationName(connection)}</small>}
            </button>})}
        </div>
      </div>
    </div>
    <div className="map-camera" aria-label="Graph view controls">
      <button aria-label="Zoom out" title="Zoom out" disabled={scale<=.2} onClick={()=>setScale(s=>Math.max(.2,s-.15))}><Minus/></button>
      <output aria-label="Zoom level">{Math.round(scale*100)}%</output>
      <button aria-label="Zoom in" title="Zoom in" disabled={scale>=2.5} onClick={()=>setScale(s=>Math.min(2.5,s+.15))}><Plus/></button>
      <button aria-label="Zoom to fit" title="Zoom to fit" onClick={()=>{const el=frame.current!;setScale(Math.min(1,el.clientWidth/layout.width,el.clientHeight/layout.height));center(n=>n+1)}}><Maximize/></button>
      <button aria-label="Zoom to node" title="Zoom to node" disabled={!selected} onClick={()=>{setScale(1.15);center(n=>n+1)}}><Crosshair/></button>
      <button aria-label="Reset view" title="Reset view" onClick={()=>{setScale(1);center(n=>n+1)}}><RotateCcw/></button>
    </div>
  </div>
}

