import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { sampleResult } from './test/fixtures'

const pdf = new File(['%PDF-1.7'], 'umowa.pdf', { type: 'application/pdf' })

function stubFetch(...responses: (() => Promise<Response>)[]) {
  const queue = [...responses]
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string) => {
      if (url.endsWith('/health')) return Promise.resolve(new Response('{"status":"ok"}'))
      const next = queue.shift()
      return next ? next() : Promise.reject(new Error('brak odpowiedzi'))
    }),
  )
}

const ok = () => Promise.resolve(new Response(JSON.stringify(sampleResult())))
const serverError = () =>
  Promise.resolve(
    new Response(JSON.stringify({ error: { message: 'Usługa AI jest chwilowo niedostępna.' } }), {
      status: 502,
    }),
  )

afterEach(() => vi.unstubAllGlobals())

function fileInput(): HTMLInputElement {
  const input = document.querySelector<HTMLInputElement>('input[type="file"]')
  if (!input) throw new Error('brak pola pliku')
  return input
}

describe('App', () => {
  it('pokazuje stan pusty ze strefą upuszczania i informacją o przetwarzaniu przez AI', () => {
    stubFetch()
    render(<App />)
    expect(screen.getByText('Przeciągnij tutaj plik PDF')).toBeInTheDocument()
    expect(screen.getByText(/przetworzony przez API OpenAI/)).toBeInTheDocument()
  })

  it('wgrywa PDF i wyświetla podsumowanie, dane oraz eksport JSON', async () => {
    stubFetch(ok)
    render(<App />)
    await userEvent.upload(fileInput(), pdf)

    expect(await screen.findByRole('heading', { name: 'Umowa serwisowa' })).toBeInTheDocument()
    // selector – ten sam tekst jest też w podglądzie JSON (<code>)
    expect(screen.getByText(/Umowa określa zasady serwisu/, { selector: 'p' })).toBeInTheDocument()
    expect(screen.getByText('Przykład sp. z o.o.', { selector: 'li' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Pobierz \.json/ })).toBeInTheDocument()
    expect(screen.getByText('Pokaż podgląd JSON')).toBeInTheDocument()
  })

  it('odrzuca plik, który nie jest PDF, bez wysyłania go', async () => {
    stubFetch()
    render(<App />)
    const txt = new File(['abc'], 'notatka.txt', { type: 'text/plain' })
    await userEvent.upload(fileInput(), txt, { applyAccept: false })
    expect(screen.getByRole('alert')).toHaveTextContent('Obsługiwane są wyłącznie pliki PDF.')
  })

  it('pokazuje błąd z opcją ponowienia, a ponowienie kończy się sukcesem', async () => {
    stubFetch(serverError, ok)
    render(<App />)
    await userEvent.upload(fileInput(), pdf)

    expect(await screen.findByText('Usługa AI jest chwilowo niedostępna.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Spróbuj ponownie' }))
    expect(await screen.findByRole('heading', { name: 'Umowa serwisowa' })).toBeInTheDocument()
  })
})
