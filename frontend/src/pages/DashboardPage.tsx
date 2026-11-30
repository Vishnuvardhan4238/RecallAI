import { ArrowRight, BookOpen, FileText, MessageSquare, Search, Sparkle, Upload } from 'lucide-react'
import { useEffect, useState } from 'react'
import { listDocuments, type DocumentRecord } from '../api/documents'
import { motion } from 'motion/react'
import { Link } from 'react-router-dom'

const quickActions = [
  { path: '/chats', icon: MessageSquare, label: 'Ask your documents', description: 'Explore questions with source citations.' },
  { path: '/search', icon: Search, label: 'Find a passage', description: 'Search your library by meaning.' },
  { path: '/study', icon: BookOpen, label: 'Continue learning', description: 'Build a learning path or review saved knowledge.' },
] as const

function PaperIllustration() {
  return (
    <div className="paper-art" aria-hidden="true">
      <div className="paper-orbit paper-orbit-one" />
      <div className="paper-orbit paper-orbit-two" />
      <div className="paper-sheet paper-back" />
      <div className="paper-sheet paper-front">
        <div className="paper-detail"><FileText size={19} /><span /></div>
        <div className="paper-title" />
        <div className="paper-rule" />
        <div className="paper-rule short" />
        <div className="paper-highlight" />
        <div className="paper-rule" />
        <div className="paper-rule short" />
      </div>
      <span className="art-sparkle"><Sparkle size={24} strokeWidth={1.6} /></span>
      <span className="art-dot" />
    </div>
  )
}

export function DashboardPage() {
  const [recent,setRecent]=useState<DocumentRecord[]|null>(null),[error,setError]=useState('')
  useEffect(()=>{
    const c=new AbortController()
    listDocuments(c.signal).then(rows=>{if(!c.signal.aborted)setRecent(rows.slice(0,3))})
      .catch(e=>{if(!c.signal.aborted)setError(e.message)})
    return ()=>c.abort()
  },[])
  return (
    <>
      <div className="page-intro">
        <h1>Welcome to RecallAI</h1>
        <p>A workspace for reading, understanding, and revisiting your documents.</p>
      </div>

      <section className="hero" aria-labelledby="hero-heading">
        <div className="hero-copy">
          <h2 id="hero-heading">Start with<br /><em>a document.</em></h2>
          <p>Find the passages that matter, ask questions grounded in your sources, and make what you read easier to revisit.</p>
          <div className="hero-actions">
            <Link className="button button-primary" to="/library">
              <Upload size={17} aria-hidden="true" /> Upload document
            </Link>
          </div>
        </div>
        <PaperIllustration />
      </section>

      <section className="dashboard-section" aria-labelledby="quick-heading">
        <h2 id="quick-heading">Quick actions</h2>
        <div className="quick-actions grid gap-3 md:grid-cols-3">
          {quickActions.map(({ path, icon: Icon, label, description }) => (
              <motion.div key={path} whileHover={{ y: -2 }} transition={{ duration: 0.15 }}>
                <Link className="action-card" to={path}>
                  <div className="action-top">
                    <span className="feature-icon"><Icon size={20} strokeWidth={1.7} aria-hidden="true" /></span>
                    <ArrowRight className="action-arrow" size={17} aria-hidden="true" />
                  </div>
                  <h3>{label}</h3>
                  <p>{description}</p>
                </Link>
              </motion.div>
          ))}
        </div>
      </section>

      <section className="dashboard-section" aria-labelledby="recent-heading">
        <div className="section-header">
          <h2 id="recent-heading">Recent documents</h2>
          <Link className="text-link" to="/library">My Documents <ArrowRight size={15} aria-hidden="true" /></Link>
        </div>
        {error?<p role="alert">{error}</p>:recent===null?<p role="status">Loading recent documents…</p>:
          recent.length?<ul className="document-list">{recent.map(d=><li className="document-row" key={d.id}>
            <FileText size={19}/><Link className="text-link" to={'/library?document='+d.id}>{d.original_filename}</Link>
            <small>{new Date(d.created_at).toLocaleDateString()}</small></li>)}</ul>:<div className="empty-documents">
          <span className="feature-icon"><FileText size={22} strokeWidth={1.6} aria-hidden="true" /></span>
          <div>
            <h3>No documents yet</h3>
            <p>Files you upload will appear in your document library.</p>
          </div>
        </div>}
      </section>
    </>
  )
}
