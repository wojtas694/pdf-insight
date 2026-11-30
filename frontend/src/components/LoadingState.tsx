import { useEffect, useState } from 'react'
import { formatFileSize } from '../lib/format'
import { FileIcon } from './icons'

interface LoadingStateProps {
  file: File
  onCancel: () => void
}

const STEPS = [
  { from: 0, label: 'Wysyłanie pliku' },
  { from: 2, label: 'Odczyt tekstu z dokumentu' },
  { from: 4, label: 'Analiza AI: podsumowanie i dane' },
] as const

const SLOW_AFTER_S = 20

export function LoadingState({ file, onCancel }: LoadingStateProps) {
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    const started = Date.now()
    const timer = window.setInterval(() => {
      setSeconds(Math.floor((Date.now() - started) / 1000))
    }, 250)
    return () => window.clearInterval(timer)
  }, [])

  const activeIndex = STEPS.reduce((acc, step, i) => (seconds >= step.from ? i : acc), 0)

  return (
    <section className="card loading" aria-busy="true" aria-labelledby="loading-title">
      <div className="loading-file">
        <span className="file-badge">
          <FileIcon />
        </span>
        <div>
          <p className="loading-file-name">{file.name}</p>
          <p className="muted">{formatFileSize(file.size)}</p>
        </div>
      </div>

      <div className="spinner" aria-hidden="true" />
      <h2 id="loading-title" className="loading-title">
        Analizuję dokument…
      </h2>

      <ol className="steps" aria-live="polite">
        {STEPS.map((step, i) => (
          <li
            key={step.label}
            className={i < activeIndex ? 'is-done' : i === activeIndex ? 'is-active' : ''}
            aria-current={i === activeIndex ? 'step' : undefined}
          >
            {step.label}
          </li>
        ))}
      </ol>

      <p className="muted small">Czas: {seconds} s</p>
      {seconds >= SLOW_AFTER_S && (
        <p className="notice" role="status">
          Trwa to dłużej niż zwykle. Serwer mógł być uśpiony – jego uruchomienie może zająć do
          minuty.
        </p>
      )}

      <button type="button" className="btn btn-ghost" onClick={onCancel}>
        Anuluj
      </button>
    </section>
  )
}
