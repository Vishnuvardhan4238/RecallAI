import '../styles/intelligence.css'
import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { listDocuments, type DocumentRecord } from '../api/documents'
import { queryLibrary, type Answer } from '../api/intelligence'

export function IntelligencePage({ mode }: { mode: 'ask' | 'search' }) {
  const [docs, setDocs] = useState<DocumentRecord[]>([])
  const [scope, setScope] = useState('')
  const [query, setQuery] = useState('')
  const [turns, setTurns] = useState<{ query: string; result: Answer }[]>([])
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    listDocuments(controller.signal).then(setDocs).catch(e => {
      if (!controller.signal.aborted) setError(e.message)
    }).finally(() => setLoading(false))
    return () => controller.abort()
  }, [])
  const ask = mode === 'ask'
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!query.trim() || busy) return
    setBusy(true)
    setError('')
    try {
      const result = await queryLibrary(mode, query.trim(), scope)
      const turn = { query, result }
      setTurns(previous => ask ? [...previous, turn] : [turn])
      if (ask) setQuery('')
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }
  return <section className="documents-page intelligence-page">
    <header><h1>{ask ? 'Ask your documents' : 'Search your documents'}</h1>
      <p>{ask ? 'Ask a question and inspect the passages behind the answer.' : 'Find passages by meaning across indexed documents.'}</p></header>
    <form onSubmit={submit}>
      <label>Sources<select disabled={busy} value={scope} onChange={e => { setScope(e.target.value); setTurns([]) }}>
        <option value="">All indexed documents</option>
        {docs.filter(d => d.ai_status === 'ready').map(d => <option key={d.id} value={d.id}>{d.original_filename}</option>)}
      </select></label>
      <label>{ask ? 'Question' : 'Search terms'}<textarea required maxLength={2000} value={query}
        disabled={busy} onChange={e => setQuery(e.target.value)} /></label>
      <button className="button button-primary" disabled={busy || !query.trim() || !docs.some(d => d.ai_status === 'ready')}>
        {busy ? 'Working…' : ask ? 'Ask question' : 'Find passages'}</button>
    </form>
    {error && <p role="alert" className="document-error">{error}</p>}
    {loading ? <p>Loading sources…</p> : !docs.some(d => d.ai_status === 'ready') &&
      <p>Process a document to begin. <Link to="/library">Open My Documents</Link></p>}
    <div aria-live="polite">{turns.map((turn, i) => <article className="answer-card" key={i}>
      <h2>{turn.query}</h2>{turn.result.answer && <p>{turn.result.answer}</p>}
      {turn.result.sources.length > 0 ? <ol>{turn.result.sources.map((s,j) => <li key={j}>
        <strong>{s.filename}</strong> · {s.page ? `Page ${s.page} · ` : ''}Passage {s.chunk_index + 1}
        <blockquote>{s.excerpt}</blockquote></li>)}</ol> : !ask && <p>No matching passages.</p>}
    </article>)}</div>
  </section>
}
