import { noticesFromHeaders, type AnalysisNotices } from '../lib/notices'
import { parseAnalysisResult, type AnalysisResult } from '../lib/schema'

/** Adres backendu z zmiennej środowiskowej (build-time). */
export const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '')

const REQUEST_TIMEOUT_MS = 90_000

export class ApiError extends Error {
  readonly retryable: boolean

  constructor(message: string, retryable = true) {
    super(message)
    this.name = 'ApiError'
    this.retryable = retryable
  }
}

interface ErrorBody {
  error?: { code?: unknown; message?: unknown }
}

async function readErrorMessage(response: Response): Promise<string | null> {
  try {
    const body = (await response.json()) as ErrorBody
    return typeof body.error?.message === 'string' ? body.error.message : null
  } catch {
    return null
  }
}

export interface AnalysisResponse {
  result: AnalysisResult // dokładnie format z briefu
  notices: AnalysisNotices // z nagłówków HTTP – do komunikatów w interfejsie
}

/** Wysyła PDF do backendu i zwraca wynik zwalidowany schematem Zod. */
export async function analyzeDocument(file: File, signal?: AbortSignal): Promise<AnalysisResponse> {
  const form = new FormData()
  form.append('file', file, file.name)

  const timeout = AbortSignal.timeout(REQUEST_TIMEOUT_MS)
  const combined = signal ? AbortSignal.any([signal, timeout]) : timeout

  let response: Response
  try {
    response = await fetch(`${API_URL}/api/analyze`, {
      method: 'POST',
      body: form,
      signal: combined,
    })
  } catch (error) {
    if (timeout.aborted) {
      throw new ApiError('Serwer nie odpowiedział na czas. Spróbuj ponownie.')
    }
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError('Brak połączenia z serwerem. Sprawdź internet i spróbuj ponownie.')
  }

  if (!response.ok) {
    const message = await readErrorMessage(response)
    // 4xx (poza 429) to problem z plikiem – ponowienie tego samego pliku nic nie da
    const retryable = response.status >= 500 || response.status === 429
    throw new ApiError(message ?? `Błąd serwera (${response.status}).`, retryable)
  }

  let data: unknown
  try {
    data = await response.json()
  } catch {
    throw new ApiError('Serwer zwrócił nieczytelną odpowiedź.')
  }

  const result = parseAnalysisResult(data)
  if (!result) {
    throw new ApiError('Odpowiedź serwera nie jest zgodna ze schematem danych.')
  }
  return { result, notices: noticesFromHeaders(response.headers) }
}

/** „Budzi” backend (darmowy hosting usypia serwer). Błędy ignorujemy. */
export function wakeServer(): void {
  fetch(`${API_URL}/health`).catch(() => undefined)
}
