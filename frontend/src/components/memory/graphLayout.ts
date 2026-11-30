export type GraphNode = { id: string; label: string; kind: string; detail: Record<string, unknown> }
export type Edge = { from_id: string; to_id: string; relation: string; inferred: boolean; evidence: string | null }
export type Graph = { nodes: GraphNode[]; edges: Edge[] }
export type Box = { x: number; y: number; w: number; h: number }
export type Layout = { boxes: Map<string, Box>; width: number; height: number; compact: boolean }
export const pageSize = 9
export const otherEnd = (edge: Edge, id: string) => edge.from_id === id ? edge.to_id : edge.from_id
export const relationName = (edge: Edge) => edge.relation.replaceAll('_', ' ')
export const kindName = (node: GraphNode) => node.kind === 'memory' && node.detail.predicate && node.detail.object ? 'structured fact' : node.kind

export function indexGraph(graph: Graph) {
  const byId = new Map(graph.nodes.map(n => [n.id, n]))
  const adjacent = new Map(graph.nodes.map(n => [n.id, [] as Edge[]]))
  for (const e of graph.edges) {
    if (!byId.has(e.from_id) || !byId.has(e.to_id)) continue
    adjacent.get(e.from_id)!.push(e)
    if (e.from_id !== e.to_id) adjacent.get(e.to_id)!.push(e)
  }
  const ranked = [...graph.nodes].sort((a,b) =>
    adjacent.get(b.id)!.length - adjacent.get(a.id)!.length || a.label.localeCompare(b.label) || a.id.localeCompare(b.id))
  // Walk each connected component before moving on to the next one.
  const ordered: GraphNode[] = [], visited = new Set<string>()
  for (const seed of ranked) {
    if (visited.has(seed.id)) continue
    const queue = [seed.id]
    visited.add(seed.id)
    for (let i=0; i<queue.length; i++) {
      const id = queue[i]
      ordered.push(byId.get(id)!)
      for (const e of adjacent.get(id)!) {
        const next = otherEnd(e,id)
        if (!visited.has(next)) { queue.push(next); visited.add(next) }
      }
    }
  }
  return { byId, adjacent, ordered, ranked }
}

export function arrange(nodes: GraphNode[], focus: string, full: boolean, viewport: number, heights: Record<string,number>): Layout {
  const compact = viewport < 580
  const boxes = new Map<string,Box>()
  const width = Math.max(viewport, compact ? 250 : 580)
  const margin = compact ? 36 : 18
  const gap = compact ? 36 : 44
  const w = compact ? Math.min(250,width-2*margin) : Math.min(224,Math.floor((width-2*margin-2*gap)/3))
  const height = (n: GraphNode) => heights[n.id] ?? 84
  const box = (n: GraphNode, x: number, y: number) => boxes.set(n.id,{x,y,w,h:height(n)})
  if (!full && !compact && nodes.length) {
    const center = nodes.find(n => n.id===focus)!
    const others = nodes.filter(n => n.id!==focus)
    const lanes = [others.filter((_,i)=>i%2===0),others.filter((_,i)=>i%2===1)]
    const span = (lane: GraphNode[]) => lane.reduce((h,n)=>h+height(n),0)+Math.max(0,lane.length-1)*gap
    const h = Math.max(300,height(center)+56,...lanes.map(l=>span(l)+56))
    box(center,(width-w)/2,(h-height(center))/2)
    lanes.forEach((lane,i)=>{
      let y=(h-span(lane))/2
      for (const n of lane) { box(n,i ? width-margin-w : margin,y); y+=height(n)+gap }
    })
    return {boxes,width,height:h,compact}
  }
  const columns = compact ? 1 : 3
  let ordered = nodes
  if (!full && nodes.length && compact) {
    const rest=nodes.slice(1), middle=Math.floor(rest.length/2)
    ordered=[...rest.slice(0,middle),nodes[0],...rest.slice(middle)]
  }
  let y=24
  for(let start=0;start<ordered.length;start+=columns) {
    const row=ordered.slice(start,start+columns)
    row.forEach((n,i)=>{
      const col = Math.floor(start/columns)%2 ? columns-i-1 : i
      box(n,compact?(width-w)/2:margin+col*(width-2*margin-w)/2,y)
    })
    y+=Math.max(...row.map(height))+gap
  }
  return {boxes,width,height:Math.max(220,y),compact}
}

export function wire(a: Box, b: Box, lane: number, focus: boolean) {
  const ay=a.y+a.h/2, by=b.y+b.h/2
  if (Math.abs(a.x-b.x)<1) {
    const left=lane%2===0
    const ax=left?a.x:a.x+a.w, bx=left?b.x:b.x+b.w
    const rail=ax+(left?-1:1)*(12+lane%3*5)
    return `M ${ax} ${ay} H ${rail} V ${by} H ${bx}`
  }
  const right=b.x>a.x, ax=right?a.x+a.w:a.x, bx=right?b.x:b.x+b.w
  if (focus || Math.abs(ay-by)<2 && Math.abs(bx-ax)<a.w) {
    const mid=(ax+bx)/2
    return `M ${ax} ${ay} C ${mid} ${ay}, ${mid} ${by}, ${bx} ${by}`
  }
  const sign=right?1:-1, offset=11+lane%3*4
  const rail=Math.min(a.y,b.y)-offset
  return `M ${ax} ${ay} H ${ax+sign*offset} V ${rail} H ${bx-sign*offset} V ${by} H ${bx}`
}

