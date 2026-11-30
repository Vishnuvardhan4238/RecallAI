import { config } from '../app/config'
import { ApiError, requestJson } from './client'

export interface DocumentRecord {
  id: string
  project_id: string | null
  original_filename: string
  file_extension: string
  file_size: number
  status: 'uploaded' | 'pending' | 'processing' | 'completed' | 'failed'
  ai_status: string
  error_code: string | null
  error_detail: string | null
  created_at: string
}

function decodeRecord(value: unknown): DocumentRecord {
  if (!value || typeof value !== 'object' || !('id' in value) || !('status' in value)) {
    throw new ApiError('invalid_response', 'The document response was invalid.')
  }
  return value as DocumentRecord
}

export function listDocuments(signal?: AbortSignal) {
  return requestJson('/documents', (value) => {
    if (!Array.isArray(value)) throw new ApiError('invalid_response', 'The document list was invalid.')
    return value.map(decodeRecord)
  }, { signal })
}

export function assignDocumentProject(id: string, projectId: string | null) {
  return requestJson('/documents/' + encodeURIComponent(id) + '/project', decodeRecord, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ project_id: projectId }),
  })
}

export async function deleteDocument(id: string) {
  if (!config.apiBaseUrl) throw new ApiError('invalid_configuration', 'The API URL is missing.')
  try {
    const response = await fetch(config.apiBaseUrl + config.apiPrefix + '/documents/' + encodeURIComponent(id), { method: 'DELETE' })
    if (!response.ok) throw new ApiError('delete_failed', 'The document could not be deleted.', response.status)
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError('connection_failed', 'The API could not be reached.')
  }
}

export function uploadDocument(file: File, onProgress: (percent: number) => void): Promise<DocumentRecord> {
  return new Promise((resolve, reject) => {
    if (!config.apiBaseUrl) {
      reject(new ApiError('invalid_configuration', 'The API URL is missing.'))
      return
    }
    const request = new XMLHttpRequest()
    request.open('POST', config.apiBaseUrl + config.apiPrefix + '/documents/upload')
    request.timeout = 60000
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round(event.loaded / event.total * 100))
    }
    request.onload = () => {
      let body: unknown
      try { body = JSON.parse(request.responseText) } catch { body = null }
      if (request.status === 201) {
        try { resolve(decodeRecord(body)) } catch (error) { reject(error) }
      } else {
        const error = body as { error?: { message?: string } } | null
        reject(new ApiError('upload_failed', error?.error?.message ?? 'The upload failed.', request.status))
      }
    }
    request.onerror = () => reject(new ApiError('connection_failed', 'The API could not be reached.'))
    request.ontimeout = () => reject(new ApiError('timeout', 'The upload took too long.'))
    const form = new FormData()
    form.append('file', file)
    request.send(form)
  })
}
