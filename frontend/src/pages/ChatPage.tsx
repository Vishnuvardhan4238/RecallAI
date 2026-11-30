import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, chatPath, type Chat, type Input, type Message, type Mode, type Turn } from '../api/dialogue'
import { listDocuments, type DocumentRecord } from '../api/documents'
import { RetrievalPreview, type PreviewResult } from '../components/chat/RetrievalPreview'
import { TextForm } from '../components/memory/MemoryForms'
import { ChatMessage } from '../components/chat/ChatMessage'
import '../styles/chat.css'

const summaries = { quick:'Quick summary', detailed:'Detailed summary', sections:'Section by section',
  takeaways:'Key takeaways', concepts:'Important concepts', actions:'Action items', executive:'Executive summary' }

export function ChatPage() {
  const [searchParams] = useSearchParams()
  const requestedConversation = searchParams.get('conversation')
  const [chats, setChats] = useState<Chat[]>([])
  const [docs, setDocs] = useState<DocumentRecord[]>([])
  const [projects, setProjects] = useState<{id:string; name:string}[]>([])
  const [project, setProject] = useState('')
  const [id, setId] = useState('')
  const [messages, setMessages] = useState<Message[]>([])
  const [filter, setFilter] = useState('')
  const [scope, setScope] = useState<string[]>([])
  const [mode, setMode] = useState<Mode>('question')
  const [style, setStyle] = useState<keyof typeof summaries>('quick')
  const [query, setQuery] = useState('')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [previewOnly,setPreviewOnly]=useState(false),[preview,setPreview]=useState<PreviewResult|null>(null)
  const [renaming,setRenaming]=useState(false)
  useEffect(()=>{setPreview(null);setRenaming(false)},[project,id,mode,scope,query])
  async function inspect(){
    await action('Retrieving local evidence…', async()=>setPreview(await api<PreviewResult>('/chat/retrieval-preview','POST',
      {query:query.trim(),mode,project_id:project||null,document_ids:mode==='question'&&scope.length?scope:null,conversation_id:id||null})))
  }
  const retry = useRef<{id:string; turn:Turn} | null>(null)
  const reload = async () => setChats(await api<Chat[]>('/conversations'))
  const history = (key: string) => api<Message[]>(chatPath(key) + '/messages')
  useEffect(() => {
    let active = true
    Promise.all([api<Chat[]>('/conversations'), listDocuments(), api<{id:string; name:string}[]>('/projects')]).then(([c,d,p]) => {
      if (active) {
        setChats(c); setDocs(d.filter(item => item.ai_status === 'ready')); setProjects(p)
        const match = c.find(item => item.id === requestedConversation)
        if (match) {
          setId(match.id); setProject(match.project_id ?? '')
          void history(match.id).then(setMessages).catch(e => setError(e.message))
        }
      }
    }).catch(e => { if (active) setError(e.message) })
    return () => { active = false }
  }, [requestedConversation])
  async function action(label: string, job: () => Promise<void>) {
    setBusy(label); setError('')
    try { await job() } catch (e) { setError((e as Error).message) } finally { setBusy('') }
  }
  function select(key: string, turns: Message[]) {
    setId(key); setMessages(turns); setQuery(''); setPreviewOnly(false); setPreview(null); retry.current = null
    const target = chats.find(c => c.id === key)
    if(target)setProject(target.project_id ?? '')
    const last = turns.filter(m => m.role === 'user').at(-1)?.response_metadata?.input
    setMode(last?.mode ?? 'question'); setScope(last?.document_ids ?? [])
    setStyle((last?.summary_type as keyof typeof summaries) || 'quick')
  }
  async function create() {
    const chat = await api<Chat>('/conversations','POST',{project_id:project||null})
    setChats(old => [chat, ...old]); setId(chat.id)
    return chat.id
  }
  async function send(regenerate = false, again = false) {
    await action('Generating answer…', async () => {
      const key = id || await create()
      const question = query.trim() || (mode === 'summary' ? summaries[style] : 'Compare these documents.')
      const input: Input = regenerate ? messages.at(-2)!.response_metadata!.input! :
        { query:question, mode, summary_type:style, project_id:project||null,
          document_ids: mode !== 'general' && scope.length ? scope : null }
      const turn: Turn = again && retry.current?.id === key ? retry.current.turn :
        {...input, after:messages.at(-1)?.id ?? null, request_id:crypto.randomUUID(), regenerate}
      retry.current = {id:key, turn}
      await api(chatPath(key) + '/turns','POST',turn)
      setMessages(await history(key)); setQuery(''); retry.current = null; await reload()
    })
  }
  const selected = chats.find(c => c.id === id)
  const visibleDocs = docs.filter(d => !project || d.project_id === project)
  const last = messages.at(-1)
  const valid = mode === 'summary' ? scope.length === 1 : mode === 'compare' ?
    (scope.length || visibleDocs.length) >= 2 : !!query.trim()
  return <section className="dialogue"><h1>AI Chat</h1>
    <fieldset disabled={!!busy} className="chat-grid"><aside aria-label="Conversation history">
      <button className="button button-primary" onClick={() => void action('Creating…', async () => select(await create(), []))}>New chat</button>
      <input aria-label="Search conversations" placeholder="Search conversations" value={filter} onChange={e => setFilter(e.target.value)}/>
      {chats.filter(c => c.title.toLowerCase().includes(filter.toLowerCase())).map(c =>
        <button key={c.id} className={c.id === id ? 'selected' : ''} onClick={() => void action('Opening…', async () => select(c.id, await history(c.id)))}>{c.title}</button>)}
    </aside><div className="chat-main"><header><h2>{selected?.title ?? 'New conversation'}</h2>
      <label>Project context<select value={project} onChange={e => { setProject(e.target.value); setId(''); setMessages([]); setScope([]) }}>
        <option value="">General workspace</option>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      {selected && <div className="chat-tools">
        {renaming?<TextForm label="Conversation title" initial={selected.title} onCancel={()=>setRenaming(false)} onSave={title=>action('Renaming…',async()=>{
          await api(chatPath(id),'PATCH',{title});await reload();setRenaming(false)})}/>:<button onClick={()=>setRenaming(true)}>Rename</button>}
        <button onClick={() => { if (window.confirm('Clear all messages in this conversation?')) void action('Clearing…',async () => {await api(chatPath(id)+'/messages','DELETE'); select(id,[]); await reload()}) }}>Clear</button>
        <button onClick={() => { if (window.confirm('Delete this conversation?')) void action('Deleting…',async () => { await api(chatPath(id),'DELETE'); select('',[]); await reload() }) }}>Delete</button>
      </div>}</header>
      {!messages.length && <p>Choose your sources and ask a question to start.</p>}
      {messages.map(m => <ChatMessage key={m.id} message={m}/>)}
      {last?.role === 'assistant' && <div className="chat-tools">
        {messages.at(-2)?.response_metadata?.input && <button onClick={() => void send(true)}>Regenerate answer</button>}
        {last.response_metadata?.suggestions?.map((s,i) => <button key={i} onClick={() => {setQuery(s);setMode(mode === 'general' ? 'general' : 'question')}}>{s}</button>)}
      </div>}
      <form onSubmit={e => { e.preventDefault(); if(valid) void (previewOnly?inspect():send()) }}>
        <label>Task<select value={mode} onChange={e => {setMode(e.target.value as Mode);setPreviewOnly(false)}}>
          <option value="question">Ask documents</option><option value="summary">Summarize</option>
          <option value="compare">Compare documents</option><option value="general">General knowledge</option></select></label>
        {mode === 'summary' && <label>Summary type<select value={style} onChange={e => setStyle(e.target.value as keyof typeof summaries)}>
          {Object.entries(summaries).map(([k,v]) => <option key={k} value={k}>{v}</option>)}</select></label>}
        {mode !== 'general' && <fieldset><legend>Sources</legend>
          <label><input type="checkbox" checked={!scope.length} onChange={() => setScope([])}/>All indexed documents</label>
          {visibleDocs.map(d => <label key={d.id}><input type="checkbox" checked={scope.includes(d.id)} onChange={e => setScope(
            e.target.checked ? [...scope,d.id] : scope.filter(k => k !== d.id))}/>{d.original_filename}</label>)}
          {mode === 'summary' && <small>Select one document.</small>}
          {mode === 'compare' && <small>Select at least two documents, or all indexed documents.</small>}
        </fieldset>}
        <label>Question or instructions<textarea value={query} maxLength={2000} onChange={e => setQuery(e.target.value)}/></label>
        {(mode==='question'||mode==='general')&&<label><input type="checkbox" checked={previewOnly} onChange={e=>{setPreviewOnly(e.target.checked);setPreview(null)}}/>Preview retrieval only</label>}
        <button className="button button-primary" disabled={!valid}>{previewOnly?'Inspect retrieval':'Send'}</button>
      </form>
      {preview&&previewOnly&&<RetrievalPreview result={preview}/>}
      {error && <p role="alert">{error} {retry.current && <button onClick={() => void send(false,true)}>Retry failed response</button>}</p>}
    </div></fieldset><p role="status" aria-live="polite">{busy}</p>
  </section>
}
