import { useState } from 'react'
import { downloadJson, jsonFileName, toPrettyJson } from '../lib/download'
import type { AnalysisResult } from '../lib/schema'
import { ChevronIcon, CodeIcon, CopyIcon, DownloadIcon } from './icons'

interface JsonPanelProps {
  result: AnalysisResult
}

/** Rozwijany podgląd JSON (natywny <details> – działa z klawiatury bez dodatkowego kodu). */
export function JsonPanel({ result }: JsonPanelProps) {
  const [copied, setCopied] = useState(false)
  const json = toPrettyJson(result)

  async function copy() {
    try {
      await navigator.clipboard.writeText(json)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopied(false)
    }
  }

  return (
    <section className="card json-panel" aria-label="Dane w formacie JSON">
      <div className="json-toolbar">
        <div className="json-heading">
          <span className="card-icon">
            <CodeIcon />
          </span>
          <div>
            <h3>Dane JSON</h3>
            <p className="muted small">{jsonFileName(result.document.fileName)}</p>
          </div>
        </div>
        <div className="actions">
          <button type="button" className="btn btn-ghost" onClick={copy}>
            <CopyIcon width={16} height={16} />
            <span aria-live="polite">{copied ? 'Skopiowano' : 'Kopiuj'}</span>
          </button>
          <button type="button" className="btn btn-primary" onClick={() => downloadJson(result)}>
            <DownloadIcon width={16} height={16} />
            Pobierz .json
          </button>
        </div>
      </div>

      <details className="json-details">
        <summary>
          <ChevronIcon width={18} height={18} className="chevron" />
          Pokaż podgląd JSON
        </summary>
        {/* Tekst renderowany jako zwykły tekst – React automatycznie go escapuje */}
        <pre className="json-code" tabIndex={0}>
          <code>{json}</code>
        </pre>
      </details>
    </section>
  )
}
