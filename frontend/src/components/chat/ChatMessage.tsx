import { useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api, type Message } from '../../api/dialogue'
import type { Source } from '../../api/intelligence'
import { config } from '../../app/config'

function Evidence({ source, number, anchor }: { source: Source; number: number; anchor: string }) {
  const [preview, setPreview] = useState('')
  const [busy, setBusy] = useState(false)
  const path = '/documents/' + source.document_id
  async function load() {
    setBusy(true)
    try {
      const chunks = await api<Source[]>(path + '/chunks?offset=' + source.chunk_index + '&limit=1')
      setPreview(chunks[0]?.chunk_id === source.chunk_id ? chunks[0].excerpt : 'This source passage has changed.')
    } catch { setPreview('The original passage is unavailable.') }
    finally { setBusy(false) }
  }
  return <details id={anchor}><summary>[{number}] {source.filename} · {source.page ? 'Page ' + source.page : 'Passage ' + (source.chunk_index + 1)}</summary>
    <blockquote>{source.excerpt}</blockquote>
    <button disabled={busy} onClick={() => void load()}>View supporting passage</button>
    <a target="_blank" rel="noreferrer" href={config.apiBaseUrl + config.apiPrefix + path + '/original' + (source.page ? '#page=' + source.page : '')}>Open original</a>
    {preview && <p>{preview}</p>}</details>
}

export function ChatMessage({ message }: { message: Message }) {
  const [copied, setCopied] = useState('')
  const sources = message.response_metadata?.sources ?? []
  const anchor = (i: number) => 'citation-' + message.id + '-' + i
  const content = message.content.replace(/\[(\d+)\](?!\()/g, (label, n) =>
    sources[Number(n) - 1] ? '[' + label + '](#' + anchor(Number(n)) + ')' : label)
  return <article className={'chat-message ' + message.role}>
    <header><strong>{message.role === 'assistant' ? 'RecallAI' : message.role === 'user' ? 'You' : 'System'}</strong>
      <time dateTime={message.created_at}>{new Date(message.created_at).toLocaleString()}</time></header>
    <Markdown remarkPlugins={[remarkGfm]} skipHtml components={{ img: () => null, a: ({href, children}) => href?.startsWith('#citation-')
      ? <a href={href} onClick={() => { const item = document.getElementById(href.slice(1)); if (item instanceof HTMLDetailsElement) item.open = true }}>{children}</a>
      : <span>{children}</span> }}>{content}</Markdown>
    {sources.map((s,i) => <Evidence key={i} number={i+1} source={s} anchor={anchor(i+1)} />)}
    {!!message.response_metadata?.memories?.length && <details><summary>Saved memories used</summary>
      {message.response_metadata.memories.map(m=><p key={m.id}>{m.content} · {m.source}</p>)}</details>}
    {message.role === 'assistant' && <button onClick={() => navigator.clipboard.writeText(message.content)
      .then(() => setCopied('Copied')).catch(() => setCopied('Copy unavailable'))}>{copied || 'Copy answer'}</button>}
  </article>
}
