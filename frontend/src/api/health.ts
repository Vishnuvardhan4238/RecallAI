import { ApiError, requestJson } from './client'

export interface Health {
  status: 'ok'
  application: string
  version: string
}

function decodeHealth(value: unknown): Health {
  if (typeof value === 'object' && value !== null) {
    const data = value as Record<string, unknown>
    if (data.status === 'ok' && typeof data.application === 'string' && typeof data.version === 'string') {
      return { status: data.status, application: data.application, version: data.version }
    }
  }
  throw new ApiError('invalid_response', 'The API returned an unexpected health response.')
}

export function getHealth(signal: AbortSignal) {
  return requestJson('/health/live', decodeHealth, { signal, cache: 'no-store' })
}
