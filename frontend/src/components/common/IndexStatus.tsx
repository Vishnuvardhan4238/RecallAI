import { useEffect, useState } from 'react'
import { processDocument, progress, type Progress } from '../../api/intelligence'

export function IndexStatus({ id }: { id: string }) {
  const [value, setValue] = useState<Progress | null>(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>
    async function update() {
      try {
        const next = await progress(id)
        if (!active) return
        setValue(next)
        if (['queued', 'chunking', 'embedding', 'indexing'].includes(next.status))
          timer = setTimeout(update, 2000)
      } catch (e) { if (active) setError((e as Error).message) }
    }
    void update()
    return () => { active = false; clearTimeout(timer) }
  }, [id, version])
  async function retry() {
    setSubmitting(true)
    setError('')
    try { await processDocument(id); setVersion(n => n + 1) }
    catch (e) { setError((e as Error).message) }
    finally { setSubmitting(false) }
  }
  return <div className="index-state">
    <span aria-live="polite">Search index · {value?.status.replace('_', ' ') ?? 'checking'}
      {value?.status === 'embedding' && ` (${value.embedded}/${value.total})`}</span>
    {value && ['failed', 'pending', 'needs_reindex', 'interrupted'].includes(value.status) && <button type="button" disabled={submitting} onClick={() => void retry()}>
      {submitting ? 'Requesting…' : 'Process / retry'}</button>}
    {(error || value?.error) && <small role="alert">{error || value?.error}</small>}
  </div>
}
