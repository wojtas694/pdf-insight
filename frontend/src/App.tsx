import { useCallback, useEffect, useRef, useState } from 'react'
import { analyzeDocument, ApiError, wakeServer } from './api/client'
import { DropZone } from './components/DropZone'
import { ErrorState } from './components/ErrorState'
import { HistoryList } from './components/HistoryList'
import { ShieldIcon } from './components/icons'
import { LoadingState } from './components/LoadingState'
import { ResultView } from './components/ResultView'
import { addToHistory, clearHistory, loadHistory, type HistoryEntry } from './lib/history'
import type { AnalysisNotices } from './lib/notices'
import type { AnalysisResult } from './lib/schema'
import { validatePdfFile } from './lib/validateFile'

/** Stan aplikacji jako „maszyna stanów” – zawsze dokładnie jeden z wariantów. */
type ViewState =
  | { status: 'idle' }
  | { status: 'loading'; file: File }
  | { status: 'success'; result: AnalysisResult; notices: AnalysisNotices }
  | { status: 'error'; message: string; file: File; canRetry: boolean }

export default function App() {
  const [state, setState] = useState<ViewState>({ status: 'idle' })
  const [fileError, setFileError] = useState<string | null>(null)
  const [history, setHistory] = useState<HistoryEntry[]>(() => loadHistory())
  const abortRef = useRef<AbortController | null>(null)

  // Budzimy backend od razu po wejściu na stronę (darmowy hosting usypia serwer)
  useEffect(() => {
    wakeServer()
  }, [])

  // Każda zmiana ekranu (ładowanie, wynik, błąd) zaczyna się od góry strony
  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [state.status])

  // Upuszczenie pliku poza strefą nie może otworzyć PDF w przeglądarce zamiast aplikacji
  useEffect(() => {
    const prevent = (e: DragEvent) => e.preventDefault()
    window.addEventListener('dragover', prevent)
    window.addEventListener('drop', prevent)
    return () => {
      window.removeEventListener('dragover', prevent)
      window.removeEventListener('drop', prevent)
    }
  }, [])

  const analyze = useCallback(async (file: File) => {
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller
    setState({ status: 'loading', file })
    try {
      const { result, notices } = await analyzeDocument(file, controller.signal)
      setHistory(addToHistory(result, notices))
      setState({ status: 'success', result, notices })
    } catch (error) {
      if (controller.signal.aborted) return // anulowane przez użytkownika
      const apiError =
        error instanceof ApiError ? error : new ApiError('Wystąpił nieoczekiwany błąd.')
      setState({ status: 'error', message: apiError.message, file, canRetry: apiError.retryable })
    }
  }, [])

  function handleFile(file: File) {
    const validationError = validatePdfFile(file)
    setFileError(validationError)
    if (!validationError) void analyze(file)
  }

  function reset() {
    abortRef.current?.abort()
    setFileError(null)
    setState({ status: 'idle' })
  }

  return (
    <div className="app">
      <header className="topbar">
        <button type="button" className="brand" onClick={reset} aria-label="PDF Insight – start">
          <img src={`${import.meta.env.BASE_URL}favicon.svg`} alt="" width={28} height={28} />
          <span>PDF Insight</span>
        </button>
        {state.status === 'success' && (
          <button type="button" className="btn btn-ghost" onClick={reset}>
            Nowa analiza
          </button>
        )}
      </header>

      <main className="container">
        {state.status === 'idle' && (
          <>
            <section className="hero">
              <h1>
                Z PDF do <span className="gradient-text">konkretów</span>
              </h1>
              <p className="lead">
                Wgraj dokument, a w kilka sekund otrzymasz krótkie podsumowanie, najważniejsze
                punkty, kwoty i daty – oraz plik JSON gotowy do dalszego użycia.
              </p>
            </section>
            <DropZone onFile={handleFile} error={fileError} />
            <p className="privacy">
              <ShieldIcon width={16} height={16} />
              Plik zostanie wysłany na serwer aplikacji i przetworzony przez API OpenAI. Nie
              przesyłaj dokumentów zawierających dane wrażliwe.
            </p>
            <HistoryList
              entries={history}
              onOpen={(entry) =>
                setState({ status: 'success', result: entry.result, notices: entry.notices })
              }
              onClear={() => {
                clearHistory()
                setHistory([])
              }}
            />
          </>
        )}

        {state.status === 'loading' && <LoadingState file={state.file} onCancel={reset} />}

        {state.status === 'error' && (
          <ErrorState
            message={state.message}
            canRetry={state.canRetry}
            onRetry={() => void analyze(state.file)}
            onReset={reset}
          />
        )}

        {state.status === 'success' && <ResultView result={state.result} notices={state.notices} />}
      </main>

      <footer className="footer">
        <p>
          PDF Insight · React + FastAPI + LangChain ·{' '}
          <a href="https://github.com/wojtas694/pdf-insight" target="_blank" rel="noreferrer">
            kod źródłowy
          </a>
        </p>
      </footer>
    </div>
  )
}
