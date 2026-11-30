import { RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { ApiError } from '../../api/client'
import { getHealth } from '../../api/health'

type Status =
  | { kind: 'checking' }
  | { kind: 'online'; version: string }
  | { kind: 'offline'; message: string }

export function ApiStatus() {
  const [attempt, setAttempt] = useState(0)
  const [status, setStatus] = useState<Status>({ kind: 'checking' })

  useEffect(() => {
    const controller = new AbortController()
    getHealth(controller.signal).then(
      (health) => {
        if (!controller.signal.aborted) setStatus({ kind: 'online', version: health.version })
      },
      (error: unknown) => {
        if (controller.signal.aborted) return
        setStatus({
          kind: 'offline',
          message: error instanceof ApiError ? error.message : 'The API could not be checked.',
        })
      },
    )
    return () => controller.abort()
  }, [attempt])

  return (
    <div className="api-status" data-status={status.kind}>
      <div role="status" aria-live="polite" className="api-status-text">
        <span className="status-dot" aria-hidden="true" />
        <span>{status.kind === 'online' ? 'API connected' : status.kind === 'offline' ? 'API unavailable' : 'Checking API'}</span>
        {status.kind === 'online' && <span className="api-version">v{status.version}</span>}
        {status.kind === 'offline' && <span className="sr-only">. {status.message}</span>}
      </div>
      {status.kind === 'offline' && (
        <button
          type="button"
          className="icon-button retry-button"
          aria-label="Retry API connection"
          title={status.message}
          onClick={() => {
            setStatus({ kind: 'checking' })
            setAttempt((count) => count + 1)
          }}
        >
          <RefreshCw size={15} aria-hidden="true" />
        </button>
      )}
    </div>
  )
}
