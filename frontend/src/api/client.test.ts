import { afterEach, describe, expect, it, vi } from 'vitest'
import { sampleResult } from '../test/fixtures'
import { analyzeDocument, ApiError } from './client'

const file = new File(['%PDF-1.7'], 'umowa.pdf', { type: 'application/pdf' })

function mockFetch(response: Response | Error) {
  const fn = vi.fn(() =>
    response instanceof Error ? Promise.reject(response) : Promise.resolve(response),
  )
  vi.stubGlobal('fetch', fn)
  return fn
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

afterEach(() => vi.unstubAllGlobals())

describe('analyzeDocument', () => {
  it('wysyła plik w polu "file" i zwraca zwalidowany wynik', async () => {
    const fetchMock = mockFetch(json(sampleResult()))
    const { result, notices } = await analyzeDocument(file)
    expect(result.document.type).toBe('umowa')
    expect(notices).toEqual({ truncated: false, ocrPages: [], unreadPages: [] })
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toMatch(/\/api\/analyze$/)
    expect((init.body as FormData).get('file')).toBeInstanceOf(File)
  })

  it('odczytuje informacje o OCR i przycięciu z nagłówków HTTP', async () => {
    mockFetch(
      new Response(JSON.stringify(sampleResult()), {
        headers: { 'X-Truncated': 'true', 'X-Ocr-Pages': '3, 11', 'X-Unread-Pages': '' },
      }),
    )
    const { notices } = await analyzeDocument(file)
    expect(notices).toEqual({ truncated: true, ocrPages: [3, 11], unreadPages: [] })
  })

  it('odrzuca odpowiedź niezgodną ze schematem', async () => {
    mockFetch(json({ ...sampleResult(), keyPoints: [] }))
    await expect(analyzeDocument(file)).rejects.toThrow(/schematem/)
  })

  it('przekazuje polski komunikat błędu z backendu', async () => {
    mockFetch(json({ error: { code: 'no_text', message: 'Dokument nie zawiera tekstu.' } }, 422))
    const error = await analyzeDocument(file).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).message).toBe('Dokument nie zawiera tekstu.')
    expect((error as ApiError).retryable).toBe(false)
  })

  it('błędy serwera (5xx) można ponowić', async () => {
    mockFetch(json({ error: { message: 'Usługa AI jest chwilowo niedostępna.' } }, 502))
    const error = (await analyzeDocument(file).catch((e: unknown) => e)) as ApiError
    expect(error.retryable).toBe(true)
  })

  it('zgłasza brak połączenia', async () => {
    mockFetch(new TypeError('Failed to fetch'))
    await expect(analyzeDocument(file)).rejects.toThrow(/Brak połączenia/)
  })
})
