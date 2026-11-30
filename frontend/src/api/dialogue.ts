import { requestJson } from './client'
import type { Source } from './intelligence'
export type Chat = { id: string; title: string; updated_at: string; project_id: string | null }
export type Mode = 'question' | 'summary' | 'compare' | 'general'
export type Input = { query: string; mode: Mode; document_ids: string[] | null; summary_type: string; project_id: string | null }
export type Turn = Input & { after: string | null; request_id: string; regenerate: boolean }
export type Message = { id: string; role: string; content: string; created_at: string;
  response_metadata?: { sources?: Source[]; suggestions?: string[]; input?: Input;
    memories?: {id:string;content:string;source:string}[] } | null }

export function api<T>(path: string, method = 'GET', body?: unknown) {
  return requestJson(path, value => value as T, {
    method, headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined,
  }, method === 'POST' && path.endsWith('/turns') ? 600000 : 20000)
}

export const chatPath = (id: string) => '/conversations/' + id
