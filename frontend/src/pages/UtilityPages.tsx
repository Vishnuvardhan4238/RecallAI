import { ArrowLeft, Compass } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'

export function FeaturePage({
  title, icon: Icon, description, stage,
}: {
  title: string
  icon: LucideIcon
  description: string
  stage: string
}) {
  return (
    <section className="utility-page" aria-labelledby="feature-title">
      <span className="feature-icon"><Icon size={24} aria-hidden="true" /></span>
      <h1 id="feature-title">{title}</h1>
      <p>{description}</p>
      {stage && <p className="stage-message">{stage}</p>}
      <Link to="/" className="button button-secondary"><ArrowLeft size={16} aria-hidden="true" /> Back to dashboard</Link>
    </section>
  )
}

export function NotFoundPage() {
  return (
    <FeaturePage
      title="Page not found"
      icon={Compass}
      description="This address does not match a RecallAI page."
      stage=""
    />
  )
}
