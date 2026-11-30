import type { AnalysisResult } from './schema'

export function toPrettyJson(result: AnalysisResult): string {
  return JSON.stringify(result, null, 2)
}

/** "umowa (1).pdf" -> "umowa-1.json" */
export function jsonFileName(pdfName: string): string {
  const base = pdfName
    .replace(/\.pdf$/i, '')
    .replace(/[^\p{L}\p{N}_-]+/gu, '-')
    .replace(/^-+|-+$/g, '')
  return `${base || 'analiza'}.json`
}

export function downloadJson(result: AnalysisResult): void {
  const blob = new Blob([toPrettyJson(result)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = jsonFileName(result.document.fileName)
  link.click()
  URL.revokeObjectURL(url)
}
