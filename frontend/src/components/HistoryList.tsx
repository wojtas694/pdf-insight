import { documentTypeLabel } from '../lib/format'
import type { HistoryEntry } from '../lib/history'
import { ClockIcon } from './icons'

interface HistoryListProps {
  entries: HistoryEntry[]
  onOpen: (entry: HistoryEntry) => void
  onClear: () => void
}

const timeFormat = new Intl.DateTimeFormat('pl-PL', { dateStyle: 'short', timeStyle: 'short' })

export function HistoryList({ entries, onOpen, onClear }: HistoryListProps) {
  if (entries.length === 0) return null

  return (
    <section className="history" aria-labelledby="history-title">
      <div className="history-header">
        <h2 id="history-title">
          <ClockIcon width={16} height={16} /> Ostatnie analizy
        </h2>
        <button type="button" className="btn-text" onClick={onClear}>
          Wyczyść
        </button>
      </div>
      <ul>
        {entries.map((entry) => (
          <li key={entry.id}>
            <button type="button" className="history-item" onClick={() => onOpen(entry)}>
              <span className="history-name">{entry.result.document.fileName}</span>
              <span className="history-meta">
                {documentTypeLabel(entry.result.document.type)} ·{' '}
                {timeFormat.format(new Date(entry.savedAt))}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <p className="muted small">Historia jest zapisana tylko w tej przeglądarce.</p>
    </section>
  )
}
