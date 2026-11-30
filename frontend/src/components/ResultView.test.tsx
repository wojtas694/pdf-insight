import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { NO_NOTICES } from '../lib/notices'
import { sampleResult } from '../test/fixtures'
import { ResultView } from './ResultView'

describe('ResultView – komunikaty o przetwarzaniu', () => {
  it('informuje, że strona została odczytana ze skanu', () => {
    render(<ResultView result={sampleResult()} notices={{ ...NO_NOTICES, ocrPages: [11] }} />)
    expect(screen.getByText(/Strona 11 była skanem/)).toBeInTheDocument()
  })

  it('informuje o skanach, których nie udało się odczytać', () => {
    render(<ResultView result={sampleResult()} notices={{ ...NO_NOTICES, unreadPages: [3, 4] }} />)
    expect(screen.getByText(/Nie udało się odczytać zeskanowanych stron 3, 4/)).toBeInTheDocument()
  })

  it('informuje o przycięciu bardzo długiego dokumentu', () => {
    render(<ResultView result={sampleResult()} notices={{ ...NO_NOTICES, truncated: true }} />)
    expect(screen.getByText(/przeanalizowano jego/)).toBeInTheDocument()
  })

  it('nie pokazuje komunikatów dla zwykłego PDF', () => {
    render(<ResultView result={sampleResult()} />)
    expect(screen.queryByText(/OCR|przeanalizowano jego/)).not.toBeInTheDocument()
  })
})
