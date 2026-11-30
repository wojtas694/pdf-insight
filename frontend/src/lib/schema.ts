import { z } from 'zod'
import { ISO_4217_CODES } from './currencies'

/**
 * Schemat wyniku analizy – lustrzane odbicie modeli Pydantic z backendu (sekcja 04 briefu).
 * Odpowiedź API jest walidowana tym schematem ZANIM cokolwiek zostanie wyświetlone.
 */

export const DOCUMENT_TYPES = ['faktura', 'umowa', 'oferta', 'raport', 'inne'] as const

const isoDate = z.iso.date() // RRRR-MM-DD, sprawdza też, czy dzień istnieje
const languageCode = z.string().regex(/^[a-z]{2}$/, 'Kod języka ISO 639-1')
const currencyCode = z
  .string()
  .regex(/^[A-Z]{3}$/, 'Kod waluty ISO 4217')
  .refine((code) => ISO_4217_CODES.has(code), 'Nieznany kod waluty ISO 4217')

export const amountSchema = z.object({
  value: z.number().finite(),
  currency: currencyCode.nullable(),
  context: z.string(),
})

export const dateMentionSchema = z.object({
  date: isoDate,
  context: z.string(),
})

export const analysisResultSchema = z.object({
  document: z.object({
    fileName: z.string(),
    pages: z.number().int().nonnegative(),
    language: languageCode,
    type: z.enum(DOCUMENT_TYPES),
    title: z.string().nullable(),
    date: isoDate.nullable(),
  }),
  summary: z.string().min(1),
  keyPoints: z.array(z.string()).min(3).max(7),
  entities: z.object({
    organizations: z.array(z.string()),
    people: z.array(z.string()),
  }),
  amounts: z.array(amountSchema),
  dates: z.array(dateMentionSchema),
  keywords: z.array(z.string()),
  // Pole dodatkowe (brief pozwala dodawać pola). Opcjonalne, by schemat przyjmował też
  // pliki JSON w minimalnej postaci z briefu.
  meta: z
    .object({
      model: z.string(),
      chunks: z.number().int().positive(),
      characters: z.number().int().nonnegative(),
      truncated: z.boolean(),
      // Opcjonalne: wpisy historii zapisane przed dodaniem OCR nie mają tych pól
      ocrPages: z.array(z.number().int().positive()).optional(),
      unreadPages: z.array(z.number().int().positive()).optional(),
      generatedAt: z.iso.datetime({ offset: true }), // ISO 8601 ze strefą czasową
    })
    .optional(),
})

export type AnalysisResult = z.infer<typeof analysisResultSchema>
export type Amount = z.infer<typeof amountSchema>
export type DocumentType = (typeof DOCUMENT_TYPES)[number]

export function parseAnalysisResult(data: unknown): AnalysisResult | null {
  const parsed = analysisResultSchema.safeParse(data)
  return parsed.success ? parsed.data : null
}
