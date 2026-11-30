import { BookOpen, Command } from 'lucide-react'
import { Link, NavLink } from 'react-router-dom'
import { navigation } from '../../app/navigation'

export function Brand({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <Link to="/" className="brand" onClick={onNavigate} aria-label="RecallAI dashboard">
      <span className="brand-mark"><BookOpen size={20} strokeWidth={1.8} aria-hidden="true" /></span>
      <span className="brand-name">Recall<span>AI</span></span>
    </Link>
  )
}

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="sidebar-content">
      <Brand onNavigate={onNavigate} />
      <nav aria-label="Workspace navigation" className="sidebar-nav">
        <div className="nav-caption">Workspace</div>
        {navigation.map(({ path, title, icon: Icon }) => (
          <NavLink key={path} to={path} end className="nav-link" onClick={onNavigate}>
            <Icon size={19} strokeWidth={1.75} aria-hidden="true" />
            {title}
          </NavLink>
        ))}
      </nav>
      <div className="sidebar-footer">
        <span className="workspace-icon"><Command size={17} aria-hidden="true" /></span>
        <div>
          <strong>Local workspace</strong>
          <span>Development environment</span>
        </div>
      </div>
    </div>
  )
}
