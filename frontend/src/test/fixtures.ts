import type { AnalysisResult } from '../lib/schema'

/** Przykład zgodny ze schematem z sekcji 04 briefu (+ pole meta). */
export function sampleResult(): AnalysisResult {
  return {
    document: {
      fileName: 'umowa.pdf',
      pages: 4,
      language: 'pl',
      type: 'umowa',
      title: 'Umowa serwisowa',
      date: '2026-09-01',
    },
    summary: 'Umowa określa zasady serwisu. Obowiązuje 12 miesięcy. Wynagrodzenie jest stałe.',
    keyPoints: ['Okres umowy 12 mies.', 'Wynagrodzenie 12 500 PLN', 'SLA 24h'],
    entities: { organizations: ['Przykład sp. z o.o.'], people: [] },
    amounts: [{ value: 12500, currency: 'PLN', context: 'wynagrodzenie' }],
    dates: [{ date: '2026-10-01', context: 'termin płatności' }],
    keywords: ['serwis', 'SLA'],
    meta: {
      model: 'test',
      chunks: 1,
      characters: 1000,
      truncated: false,
      ocrPages: [],
      unreadPages: [],
      generatedAt: '2026-11-30T12:00:00+00:00',
    },
  }
}
