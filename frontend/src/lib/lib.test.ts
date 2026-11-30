import { describe, expect, it } from 'vitest'
import { sampleResult } from '../test/fixtures'
import { jsonFileName } from './download'
import { formatAmount, formatDate } from './format'
import { addToHistory, clearHistory, HISTORY_LIMIT, loadHistory } from './history'
import { MAX_FILE_BYTES, validatePdfFile } from './validateFile'

function fakeFile(name: string, size: number, type = 'application/pdf'): File {
  const file = new File(['x'], name, { type })
  Object.defineProperty(file, 'size', { value: size })
  return file
}

describe('validatePdfFile', () => {
  it('akceptuje PDF do 10 MB', () => {
    expect(validatePdfFile(fakeFile('a.pdf', 1000))).toBeNull()
  })
  it('odrzuca inne typy plików', () => {
    expect(validatePdfFile(fakeFile('a.docx', 1000, 'application/msword'))).toMatch(/PDF/)
  })
  it('odrzuca pliki powyżej 10 MB', () => {
    expect(validatePdfFile(fakeFile('a.pdf', MAX_FILE_BYTES + 1))).toMatch(/10 MB/)
  })
  it('odrzuca pusty plik', () => {
    expect(validatePdfFile(fakeFile('a.pdf', 0))).toMatch(/pusty/)
  })
})

describe('format', () => {
  it('formatuje kwoty po polsku z walutą', () => {
    expect(formatAmount({ value: 12500, currency: 'PLN', context: '' }).replace(/\s/g, ' ')).toBe(
      '12 500,00 zł',
    )
  })
  it('formatuje kwotę bez waluty', () => {
    expect(formatAmount({ value: 1.5, currency: null, context: '' })).toBe('1,5')
  })
  it('formatuje datę ISO bez przesunięcia strefy czasowej', () => {
    expect(formatDate('2026-03-12')).toBe('12 marca 2026')
  })
})

describe('jsonFileName', () => {
  it('zamienia nazwę PDF na bezpieczną nazwę JSON', () => {
    expect(jsonFileName('Umowa nr 14 (kopia).PDF')).toBe('Umowa-nr-14-kopia.json')
  })
})

describe('history', () => {
  it('zapisuje i odczytuje ostatnie analizy (najnowsze pierwsze, maks. 5)', () => {
    for (let i = 0; i < HISTORY_LIMIT + 2; i++) {
      const result = sampleResult()
      result.document.fileName = `plik-${i}.pdf`
      addToHistory(result)
    }
    const history = loadHistory()
    expect(history).toHaveLength(HISTORY_LIMIT)
    expect(history[0]?.result.document.fileName).toBe(`plik-${HISTORY_LIMIT + 1}.pdf`)
  })

  it('zapisuje komunikaty obok wyniku, a starsze wpisy bez nich czyta bez błędu', () => {
    addToHistory(sampleResult(), { truncated: false, ocrPages: [11], unreadPages: [] })
    expect(loadHistory()[0]?.notices.ocrPages).toEqual([11])

    const old = [
      { id: '1', savedAt: '2026-11-30T12:00:00Z', result: { ...sampleResult(), meta: {} } },
    ]
    window.localStorage.setItem('pdf-insight:history:v1', JSON.stringify(old))
    const [entry] = loadHistory()
    expect(entry?.notices).toEqual({ truncated: false, ocrPages: [], unreadPages: [] })
    expect(entry?.result).not.toHaveProperty('meta')
  })

  it('ignoruje uszkodzone dane w localStorage', () => {
    window.localStorage.setItem('pdf-insight:history:v1', '{nie json')
    expect(loadHistory()).toEqual([])
  })

  it('czyści historię', () => {
    addToHistory(sampleResult())
    clearHistory()
    expect(loadHistory()).toEqual([])
  })
})
