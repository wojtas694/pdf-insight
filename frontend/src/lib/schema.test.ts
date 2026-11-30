import { describe, expect, it } from 'vitest'
import { sampleResult } from '../test/fixtures'
import { analysisResultSchema, parseAnalysisResult } from './schema'

describe('analysisResultSchema', () => {
  it('akceptuje poprawny wynik', () => {
    expect(parseAnalysisResult(sampleResult())).not.toBeNull()
  })

  it('akceptuje minimalny przykład z briefu (bez pola meta)', () => {
    const { meta: _meta, ...withoutMeta } = sampleResult()
    expect(analysisResultSchema.safeParse(withoutMeta).success).toBe(true)
  })

  it('akceptuje starszy wpis historii bez pól OCR w meta', () => {
    const data = sampleResult()
    if (!data.meta) throw new Error('fixture bez meta')
    const { ocrPages: _ocr, unreadPages: _unread, ...oldMeta } = data.meta
    expect(parseAnalysisResult({ ...data, meta: oldMeta })).not.toBeNull()
  })

  it('odrzuca niepoprawne numery stron OCR', () => {
    const data = sampleResult()
    expect(parseAnalysisResult({ ...data, meta: { ...data.meta, ocrPages: [0] } })).toBeNull()
  })

  it.each(['ABC', 'ZLT', 'pln', 'zł'])('odrzuca kod waluty spoza ISO 4217: %s', (currency) => {
    const data = sampleResult()
    data.amounts = [{ value: 1, currency, context: 'x' }]
    expect(parseAnalysisResult(data)).toBeNull()
  })

  it.each(['PLN', 'EUR', 'USD', 'CHF', 'XAU'])('akceptuje kod ISO 4217: %s', (currency) => {
    const data = sampleResult()
    data.amounts = [{ value: 1, currency, context: 'x' }]
    expect(parseAnalysisResult(data)).not.toBeNull()
  })

  it.each(['2026-11-30 12:00', '2026-11-30T12:00:00', '30.11.2026'])(
    'odrzuca generatedAt niezgodne z ISO 8601 (ze strefą): %s',
    (generatedAt) => {
      const data = sampleResult()
      expect(parseAnalysisResult({ ...data, meta: { ...data.meta, generatedAt } })).toBeNull()
    },
  )

  it('akceptuje brak informacji jako null i puste listy', () => {
    const data = sampleResult()
    data.document.date = null
    data.document.title = null
    data.amounts = []
    data.dates = []
    expect(parseAnalysisResult(data)).not.toBeNull()
  })

  it.each(['2026-02-31', '01.09.2026', '2026-9-1'])('odrzuca niepoprawną datę %s', (date) => {
    const data = sampleResult()
    data.dates = [{ date, context: 'x' }]
    expect(parseAnalysisResult(data)).toBeNull()
  })

  it.each(['zł', 'pln', 'EURO'])('odrzuca walutę spoza ISO 4217: %s', (currency) => {
    const data = sampleResult()
    data.amounts = [{ value: 1, currency, context: 'x' }]
    expect(parseAnalysisResult(data)).toBeNull()
  })

  it('odrzuca nieznany typ dokumentu', () => {
    const data = { ...sampleResult(), document: { ...sampleResult().document, type: 'invoice' } }
    expect(parseAnalysisResult(data)).toBeNull()
  })

  it('odrzuca kod języka spoza ISO 639-1', () => {
    const data = sampleResult()
    data.document.language = 'polski'
    expect(parseAnalysisResult(data)).toBeNull()
  })

  it.each([2, 8])('wymaga 3–7 kluczowych punktów (odrzuca %i)', (count) => {
    const data = sampleResult()
    data.keyPoints = Array.from({ length: count }, (_, i) => `punkt ${i}`)
    expect(parseAnalysisResult(data)).toBeNull()
  })

  it('odrzuca brak wymaganego pola', () => {
    const { summary: _summary, ...data } = sampleResult()
    expect(parseAnalysisResult(data)).toBeNull()
  })

  it('odrzuca kwotę, która nie jest liczbą', () => {
    const data = sampleResult() as unknown as { amounts: { value: unknown }[] }
    data.amounts = [{ value: '12 500', currency: 'PLN', context: 'x' } as { value: unknown }]
    expect(parseAnalysisResult(data)).toBeNull()
  })

  it('odrzuca dane, które w ogóle nie są obiektem', () => {
    expect(parseAnalysisResult('tekst')).toBeNull()
    expect(parseAnalysisResult(null)).toBeNull()
  })
})
