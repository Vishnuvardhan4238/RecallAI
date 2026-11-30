import { BookOpen, Files, LayoutDashboard, MessageSquare, Search, Network } from 'lucide-react'

export const featureNavigation = [
  { path: '/library', title: 'My Documents', icon: Files, description: 'Organize your PDFs, DOCX files and text files in a single library.', stage: 'Document tools arrive in Prompt 4.' },
  { path: '/chats', title: 'AI Chat', icon: MessageSquare, description: 'Ask questions about your documents and follow citations back to the source.', stage: 'Document chat arrives in Prompt 6.' },
  { path: '/search', title: 'Search', icon: Search, description: 'Find relevant passages across your library by meaning.', stage: 'Semantic search arrives in Prompt 6.' },
  { path: '/memory', title: 'Memory', icon: Network, description: 'Manage saved knowledge and projects.', stage: 'Memory tools.' },
  { path: '/study', title: 'Study Tools', icon: BookOpen, description: 'Revisit what you read with notes, flashcards and quizzes.', stage: 'Study tools arrive in Prompt 7.' },
] as const

export const navigation = [
  { path: '/intelligence', title: 'Intelligence', icon: BookOpen },
  { path: '/', title: 'Dashboard', icon: LayoutDashboard },
  ...featureNavigation,
] as const
