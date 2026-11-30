import { config } from '../app/config'

interface ApiErrorBody {
  error?: { code?: string; message?: string; request_id?: string }
}

export class ApiError extends Error {
  constructor(
    public readonly code: string,
    message: string,
    public readonly status?: number,
    public readonly requestId?: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export async function requestJson<T>(path: string, decode: (value: unknown) => T, options: RequestInit = {}, timeoutMs = config.requestTimeoutMs): Promise<T> {
  if (!config.apiBaseUrl) {
    throw new ApiError('invalid_configuration', 'Check VITE_API_BASE_URL in the frontend environment file.')
  }

  const timeout = AbortSignal.timeout(timeoutMs)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  const headers = new Headers(options.headers)
  headers.set('Accept', 'application/json')

  try {
    const response = await fetch(config.apiBaseUrl + config.apiPrefix + path, { ...options, headers, signal })
    const value: unknown = await response.json().catch((error: unknown) => {
      if (signal.aborted) throw error
      return null
    })
    if (!response.ok) {
      const body = value as ApiErrorBody | null
      const code = body?.error?.code
      const message = body?.error?.message
      throw new ApiError(
        typeof code === 'string' ? code : 'http_error',
        typeof message === 'string' ? message : 'The API could not complete the request.',
        response.status,
        response.headers.get('X-Request-ID') ?? undefined,
      )
    }
    return decode(value)
  } catch (error) {
    if (options.signal?.aborted) throw error
    if (timeout.aborted) throw new ApiError('timeout', 'The API took too long to respond.')
    if (error instanceof ApiError) throw error
    throw new ApiError('connection_failed', 'Start the local API and check the configured API URL.')
  }
}
