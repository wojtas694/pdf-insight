import { z } from 'zod'

/**
 * Informacje o przetwarzaniu dokumentu (OCR, przycięcie długiego tekstu).
 * Backend wysyła je w nagłówkach HTTP, a nie w JSON – wynik ma dokładnie format z briefu.
 */
export const noticesSchema = z.object({
  truncated: z.boolean(),
  ocrPages: z.array(z.number().int().positive()),
  unreadPages: z.array(z.number().int().positive()),
})
export type AnalysisNotices = z.infer<typeof noticesSchema>

export const NO_NOTICES: AnalysisNotices = { truncated: false, ocrPages: [], unreadPages: [] }

/** "3, 11" -> [3, 11]; pusty lub brakujący nagłówek -> []. */
function parsePageList(value: string | null): number[] {
  if (!value) return []
  return value
    .split(',')
    .map((part) => Number(part.trim()))
    .filter((page) => Number.isInteger(page) && page > 0)
}

export function noticesFromHeaders(headers: Headers): AnalysisNotices {
  return {
    truncated: headers.get('X-Truncated') === 'true',
    ocrPages: parsePageList(headers.get('X-Ocr-Pages')),
    unreadPages: parsePageList(headers.get('X-Unread-Pages')),
  }
}
