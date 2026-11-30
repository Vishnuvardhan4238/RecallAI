import { SourceOrigin } from '../memory/MemoryForms'

export type PreviewResult = {query:string;method:string;filters:Record<string,unknown>;estimated_tokens:number;examined:number;chunk_cap:number;
  memories:{id:string;content:string;score:number;source:string;source_id:string|null}[];
  chunks:{document_id:string;chunk_id:string;filename:string;chunk_index:number;page:number|null;score:number;excerpt:string;matched:string[]}[];context:unknown}

export function RetrievalPreview({result:r}:{result:PreviewResult}){
  return <section aria-label="Retrieval preview"><h3>Retrieval preview</h3><p>{r.query}</p>
    <p>{r.method}. Gemini calls: 0. Normal chat also uses semantic retrieval and may return different passages.</p>
    <p>{r.examined} indexed passages inspected (limit {r.chunk_cap}). Estimated context size: {r.estimated_tokens} tokens.</p>
    <h4>Ranked memories</h4>{r.memories.length===0&&<p>No matching active memories in this scope.</p>}
    <ol>{r.memories.map(m=><li key={m.id}>{m.content} · Score {m.score} · <SourceOrigin kind="memory" id={m.id}/> · <SourceOrigin kind={m.source} id={m.source_id}/></li>)}</ol>
    <h4>Ranked document passages</h4>{!r.chunks.length&&<p>No matching indexed passages.</p>}
    <ol>{r.chunks.map(c=><li key={c.chunk_id}><strong>{c.filename}</strong> · Passage {c.chunk_index+1}{c.page?' · Page '+c.page:''} · Score {c.score}
      <p>{c.excerpt}</p><small>Matched {c.matched.join(', ')}</small> <SourceOrigin kind="document" id={c.document_id}/></li>)}</ol>
    <details><summary>Filters and assembled context</summary><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify({filters:r.filters,context:r.context},null,2)}</pre></details></section>
}

