import { z } from 'zod'
import { analysisResultSchema, type AnalysisResult } from './schema'

/** F-09: ostatnie analizy zapisane lokalnie w przeglądarce (localStorage). */

const STORAGE_KEY = 'pdf-insight:history:v1'
export const HISTORY_LIMIT = 5

const historyEntrySchema = z.object({
  id: z.string(),
  savedAt: z.string(),
  result: analysisResultSchema,
})
export type HistoryEntry = z.infer<typeof historyEntrySchema>

export function loadHistory(storage: Storage = window.localStorage): HistoryEntry[] {
  try {
    const raw = storage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = z.array(historyEntrySchema).safeParse(JSON.parse(raw))
    // Uszkodzone lub stare dane po prostu ignorujemy
    return parsed.success ? parsed.data : []
  } catch {
    return []
  }
}

export function addToHistory(
  result: AnalysisResult,
  storage: Storage = window.localStorage,
): HistoryEntry[] {
  const entry: HistoryEntry = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    savedAt: new Date().toISOString(),
    result,
  }
  const next = [entry, ...loadHistory(storage)].slice(0, HISTORY_LIMIT)
  try {
    storage.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // Brak miejsca lub tryb prywatny – historia jest tylko udogodnieniem
  }
  return next
}

export function clearHistory(storage: Storage = window.localStorage): void {
  try {
    storage.removeItem(STORAGE_KEY)
  } catch {
    // ignorujemy
  }
}
