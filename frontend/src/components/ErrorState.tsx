import { useEffect, useRef } from 'react'
import { AlertIcon } from './icons'

interface ErrorStateProps {
  message: string
  canRetry: boolean
  onRetry: () => void
  onReset: () => void
}

export function ErrorState({ message, canRetry, onRetry, onReset }: ErrorStateProps) {
  const headingRef = useRef<HTMLHeadingElement>(null)

  // Przenosimy fokus na komunikat, żeby użytkownik klawiatury/czytnika od razu go usłyszał
  useEffect(() => {
    headingRef.current?.focus()
  }, [])

  return (
    <section className="card error-state" role="alert" aria-labelledby="error-title">
      <span className="error-icon">
        <AlertIcon width={28} height={28} />
      </span>
      <h2 id="error-title" ref={headingRef} tabIndex={-1}>
        Nie udało się przeanalizować dokumentu
      </h2>
      <p>{message}</p>
      <div className="actions">
        {canRetry && (
          <button type="button" className="btn btn-primary" onClick={onRetry}>
            Spróbuj ponownie
          </button>
        )}
        <button
          type="button"
          className={canRetry ? 'btn btn-ghost' : 'btn btn-primary'}
          onClick={onReset}
        >
          Wybierz inny plik
        </button>
      </div>
    </section>
  )
}
