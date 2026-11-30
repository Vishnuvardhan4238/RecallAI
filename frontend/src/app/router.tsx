import { createBrowserRouter } from 'react-router-dom'
import { AppShell } from '../components/layout/AppShell'
import { KnowledgeSearchPage } from '../pages/KnowledgeSearchPage'
import { DashboardPage } from '../pages/DashboardPage'
import { DocumentsPage } from '../pages/DocumentsPage'
import { NotFoundPage } from '../pages/UtilityPages'

export const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: '/library', element: <DocumentsPage /> },
      { path: '/intelligence', lazy: async () => ({ Component: (await import('../pages/InsightsPage')).InsightsPage }) },
      { path: '/chats', lazy: async () => ({ Component: (await import('../pages/ChatPage')).ChatPage }) },
      { path: '/search', element: <KnowledgeSearchPage /> },
      { path: '/memory', lazy: async () => ({ Component: (await import('../pages/MemoryPage')).MemoryPage }) },
      { path: '/study', lazy: async () => {
        const { InsightsPage } = await import('../pages/InsightsPage')
        return { Component: () => <InsightsPage initialTab="Learning paths"/> }
      }},
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
