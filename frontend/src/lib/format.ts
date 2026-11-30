import type { Amount, DocumentType } from './schema'

const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  faktura: 'Faktura',
  umowa: 'Umowa',
  oferta: 'Oferta',
  raport: 'Raport',
  inne: 'Inny dokument',
}

export function documentTypeLabel(type: DocumentType): string {
  return DOCUMENT_TYPE_LABELS[type]
}

export function languageName(code: string): string {
  try {
    const name = new Intl.DisplayNames(['pl'], { type: 'language' }).of(code)
    return name ? `${name} (${code})` : code
  } catch {
    return code
  }
}

export function formatAmount({ value, currency }: Amount): string {
  if (currency) {
    try {
      return new Intl.NumberFormat('pl-PL', { style: 'currency', currency }).format(value)
    } catch {
      // nieznany kod waluty – poniżej zwykła liczba z kodem
    }
  }
  const number = new Intl.NumberFormat('pl-PL', { maximumFractionDigits: 2 }).format(value)
  return currency ? `${number} ${currency}` : number
}

/** "2026-03-12" -> "12 marca 2026". Bez strefy czasowej, żeby data się nie przesunęła. */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number)
  if (!year || !month || !day) return iso
  return new Intl.DateTimeFormat('pl-PL', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(Date.UTC(year, month - 1, day)))
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`
  return `${(bytes / 1024 / 1024).toFixed(1).replace('.', ',')} MB`
}
