import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { sampleResult } from '../test/fixtures'
import { ResultView } from './ResultView'

function withMeta(meta: Partial<NonNullable<ReturnType<typeof sampleResult>['meta']>>) {
  const result = sampleResult()
  if (!result.meta) throw new Error('fixture bez meta')
  return { ...result, meta: { ...result.meta, ...meta } }
}

describe('ResultView – informacje o OCR', () => {
  it('informuje, że strona została odczytana ze skanu', () => {
    render(<ResultView result={withMeta({ ocrPages: [11] })} />)
    expect(screen.getByText(/Strona 11 była skanem/)).toBeInTheDocument()
  })

  it('informuje o skanach, których nie udało się odczytać', () => {
    render(<ResultView result={withMeta({ unreadPages: [3, 4] })} />)
    expect(screen.getByText(/Nie udało się odczytać zeskanowanych stron 3, 4/)).toBeInTheDocument()
  })

  it('nie pokazuje komunikatów OCR dla zwykłego PDF', () => {
    render(<ResultView result={sampleResult()} />)
    expect(screen.queryByText(/OCR/)).not.toBeInTheDocument()
  })
})
