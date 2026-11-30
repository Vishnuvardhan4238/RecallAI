import { Menu, X } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { navigation } from '../../app/navigation'
import { ApiStatus } from '../common/ApiStatus'
import { Sidebar } from './Sidebar'

export function AppShell() {
  const { pathname } = useLocation()
  const dialog = useRef<HTMLDialogElement>(null)
  const main = useRef<HTMLElement>(null)
  const lastPath = useRef(pathname)
  const reduceMotion = useReducedMotion()
  const title = navigation.find((item) => item.path === pathname)?.title ?? 'Page not found'
  const [menuOpen, setMenuOpen] = useState(false)

  useEffect(() => {
    document.title = pathname === '/' ? 'RecallAI' : title + ' · RecallAI'
    if (lastPath.current !== pathname) {
      dialog.current?.close()
      main.current?.focus()
      lastPath.current = pathname
    }
  }, [pathname, title])

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 1024px)')
    function closeOnDesktop(event: MediaQueryListEvent) {
      if (event.matches) dialog.current?.close()
    }
    desktop.addEventListener('change', closeOnDesktop)
    return () => desktop.removeEventListener('change', closeOnDesktop)
  }, [])

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <aside className="desktop-sidebar"><Sidebar /></aside>
      <dialog id="workspace-menu" ref={dialog} className="mobile-menu" aria-label="Workspace menu" onClose={() => setMenuOpen(false)}>
        <motion.div
          initial={false}
          animate={{ x: menuOpen || reduceMotion ? 0 : '-100%' }}
          transition={{ duration: reduceMotion ? 0 : 0.17 }}
          className="mobile-sidebar"
        >
          <button className="icon-button close-menu" type="button" aria-label="Close navigation" onClick={() => dialog.current?.close()}>
            <X size={22} aria-hidden="true" />
          </button>
          <Sidebar onNavigate={() => dialog.current?.close()} />
        </motion.div>
      </dialog>
      <div className="main-column">
        <header className="topbar">
          <div className="topbar-location">
            <button
              type="button"
              className="icon-button open-menu"
              aria-label="Open navigation"
              aria-haspopup="dialog"
              aria-controls="workspace-menu"
              aria-expanded={menuOpen}
              onClick={() => {
                dialog.current?.showModal()
                setMenuOpen(true)
              }}
            >
              <Menu size={22} aria-hidden="true" />
            </button>
            <span>{title}</span>
          </div>
          <ApiStatus />
        </header>
        <main id="main-content" ref={main} tabIndex={-1}>
          <motion.div
            key={pathname}
            initial={reduceMotion ? false : { opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.16 }}
            className="content"
          >
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  )
}
