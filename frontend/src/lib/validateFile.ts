export const MAX_FILE_MB = 10
export const MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024

/** Wstępna walidacja w przeglądarce. Ostateczną (w tym sygnaturę %PDF) robi backend. */
export function validatePdfFile(file: File): string | null {
  const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
  if (!isPdf) return 'Obsługiwane są wyłącznie pliki PDF.'
  if (file.size === 0) return 'Wybrany plik jest pusty.'
  if (file.size > MAX_FILE_BYTES) return `Plik jest za duży (maks. ${MAX_FILE_MB} MB).`
  return null
}
