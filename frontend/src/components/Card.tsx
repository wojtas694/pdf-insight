import { useId, type ReactNode } from 'react'

interface CardProps {
  title: string
  icon: ReactNode
  count?: number
  className?: string
  children: ReactNode
}

/** Wspólny kontener sekcji wyniku: nagłówek z ikoną (i opcjonalnym licznikiem) + treść. */
export function Card({ title, icon, count, className = '', children }: CardProps) {
  const headingId = useId()
  return (
    <section className={`card result-card ${className}`} aria-labelledby={headingId}>
      <h3 className="card-title" id={headingId}>
        <span className="card-icon">{icon}</span>
        {title}
        {count !== undefined && <span className="count">{count}</span>}
      </h3>
      {children}
    </section>
  )
}

export function EmptyValue({ children = 'Brak w dokumencie' }: { children?: ReactNode }) {
  return <p className="empty-value">{children}</p>
}
