import { Link, useSearchParams } from 'react-router-dom'
import { config } from '../app/config'
import { IndexStatus } from '../components/common/IndexStatus'
import { FileText, RefreshCw, Upload, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { assignDocumentProject, deleteDocument, listDocuments, uploadDocument } from '../api/documents'
import type { DocumentRecord } from '../api/documents'
import { requestJson } from '../api/client'

const maximum = 10 * 1024 * 1024

export function DocumentsPage() {
  const [params] = useSearchParams()
  const selectedId = params.get("document")
  const [items, setItems] = useState<DocumentRecord[]>([])
  const [projects, setProjects] = useState<{id:string;name:string}[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [progress, setProgress] = useState<number | null>(null)
  const [error, setError] = useState('')
  const picker = useRef<HTMLInputElement>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const [documents, availableProjects] = await Promise.all([listDocuments(),
        requestJson('/projects', value => value as {id:string;name:string}[])])
      setItems(documents)
      setProjects(availableProjects)
      setError('')
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not load documents.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { void refresh() }, [refresh])

  async function upload(file?: File) {
    if (!file) return
    if (file.size > maximum || file.size === 0 || !/\.(pdf|docx|txt)$/i.test(file.name)) {
      setError('Choose a PDF, DOCX or TXT file between 1 byte and 10 MB.')
      return
    }
    setBusy(true)
    setProgress(0)
    setError('')
    try {
      await uploadDocument(file, setProgress)
      await refresh()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The upload failed.')
    } finally {
      setBusy(false)
      setProgress(null)
      if (picker.current) picker.current.value = ''
    }
  }

  async function remove(item: DocumentRecord) {
    if (!window.confirm(`Delete "${item.original_filename}"?`)) return
    setBusy(true)
    try {
      await deleteDocument(item.id)
      await refresh()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The document could not be deleted.')
    } finally {
      setBusy(false)
    }
  }

  async function assign(item: DocumentRecord, projectId: string) {
    setBusy(true)
    try {
      const updated = await assignDocumentProject(item.id, projectId || null)
      setItems(current => current.map(doc => doc.id === item.id ? updated : doc))
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'The project could not be changed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="documents-page">
      <div className="section-header">
        <div><h1>My Documents</h1><p>Keep your source material in one place.</p></div>
        <button type="button" className="button button-secondary" onClick={() => void refresh()} disabled={loading || busy}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>
      <div
        className={`upload-zone ${dragging ? 'dragging' : ''}`}
        onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => { event.preventDefault(); setDragging(false); void upload(event.dataTransfer.files[0]) }}
      >
        <span className="feature-icon"><Upload size={23} /></span>
        <h2>Drop a document here</h2>
        <p>PDF, DOCX or TXT · up to 10 MB</p>
        <input ref={picker} type="file" accept=".pdf,.docx,.txt" className="sr-only" onChange={(event) => void upload(event.target.files?.[0])} />
        <button type="button" className="button button-primary" onClick={() => picker.current?.click()} disabled={busy}>Choose file</button>
        {progress !== null && <progress value={progress} max={100} aria-label="Upload progress" />}
        {busy && <p role="status">Uploading and extracting text…</p>}
      </div>
      {error && <p className="document-error" role="alert">{error}</p>}
      <div className="section-header document-list-heading"><h2>Library</h2><span>{items.length} documents</span></div>
      {selectedId&&<p><Link to="/library">View all documents</Link></p>}
      {selectedId&&!loading&&!error&&!items.some(d=>d.id===selectedId)&&<p role="status">This document is unavailable.</p>}
      {loading ? <p role="status">Loading documents…</p> : items.length === 0 ? (
        <div className="empty-documents"><FileText size={22} /><div><h3>No documents yet</h3><p>Upload a file to start your library.</p></div></div>
      ) : (
        <ul className="document-list">
          {items.filter(d=>!selectedId||d.id===selectedId).map((item) => (
            <li key={item.id} className="document-row">
              <span className="feature-icon"><FileText size={20} /></span>
              <div className="document-row-copy">
                <strong>{selectedId?item.original_filename:<Link to={'/library?document='+item.id}>{item.original_filename}</Link>}</strong>
                {selectedId&&<a href={config.apiBaseUrl+config.apiPrefix+'/documents/'+item.id+'/original'} target="_blank" rel="noreferrer">Open original document</a>}
                <span>{item.file_extension.toUpperCase()} · {(item.file_size / 1024).toFixed(1)} KB · {new Date(item.created_at).toLocaleDateString()}</span>
                {item.status === 'completed' && <IndexStatus id={item.id} />}
                {item.status === 'failed' && <span className="document-error">{item.error_detail ?? 'Text extraction failed.'}</span>}
              </div>
              <span className={`document-status status-${item.status}`}>{item.status}</span>
              <label>Project <select aria-label={`Project for ${item.original_filename}`}
                value={item.project_id ?? ''} disabled={busy} onChange={event => void assign(item, event.target.value)}>
                <option value="">General workspace</option>
                {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
              </select></label>
              <button type="button" className="icon-button" aria-label={`Delete ${item.original_filename}`} onClick={() => void remove(item)} disabled={busy}><Trash2 size={17} /></button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
