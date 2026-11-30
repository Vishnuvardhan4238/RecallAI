import { requestJson } from './client'

export interface Source {
  document_id: string
  filename: string
  chunk_id: string
  chunk_index: number
  page: number | null
  excerpt: string
  score: number | null
}
export interface Answer { answer: string; sources: Source[] }
export interface Progress { status: string; total: number; embedded: number; error: string | null }

export const progress = (id: string) => requestJson('/documents/' + id + '/intelligence', v => v as Progress)
export const processDocument = (id: string) => requestJson('/documents/' + id + '/process', () => undefined, { method: 'POST' })

export async function queryLibrary(mode: 'ask' | 'search', query: string, id: string): Promise<Answer> {
  return requestJson('/' + mode, value => mode === 'ask'
    ? value as Answer : { answer: '', sources: value as Source[] }, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, document_ids: id ? [id] : undefined }),
  }, 120000)
}
