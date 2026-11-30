import { useState, type ChangeEvent, type DragEvent } from 'react'
import { MAX_FILE_MB } from '../lib/validateFile'
import { UploadIcon } from './icons'

interface DropZoneProps {
  onFile: (file: File) => void
  error: string | null
}

/**
 * Pole „przeciągnij i upuść”. To <label> z ukrytym (ale dostępnym z klawiatury) polem
 * <input type="file">: Tab ustawia fokus, Enter/Spacja otwiera okno wyboru pliku.
 */
export function DropZone({ onFile, error }: DropZoneProps) {
  const [isDragging, setIsDragging] = useState(false)

  function handleDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    setIsDragging(false)
    const file = event.dataTransfer.files[0]
    if (file) onFile(file)
  }

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (file) onFile(file)
    event.target.value = '' // pozwala wybrać ten sam plik ponownie
  }

  return (
    <div className="dropzone-wrapper">
      <label
        className={`dropzone${isDragging ? ' is-dragging' : ''}${error ? ' has-error' : ''}`}
        onDragEnter={(e) => {
          e.preventDefault()
          setIsDragging(true)
        }}
        onDragOver={(e) => e.preventDefault()}
        onDragLeave={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setIsDragging(false)
        }}
        onDrop={handleDrop}
      >
        <input
          type="file"
          accept="application/pdf,.pdf"
          className="visually-hidden"
          onChange={handleChange}
          aria-describedby="dropzone-hint dropzone-error"
        />
        <span className="dropzone-icon">
          <UploadIcon width={28} height={28} />
        </span>
        <span className="dropzone-title">
          {isDragging ? 'Upuść plik, aby rozpocząć' : 'Przeciągnij tutaj plik PDF'}
        </span>
        <span className="dropzone-subtitle">
          lub <span className="link-like">wybierz z dysku</span>
        </span>
        <span className="dropzone-hint" id="dropzone-hint">
          PDF z warstwą tekstową · maks. {MAX_FILE_MB} MB
        </span>
      </label>
      <p className="field-error" id="dropzone-error" role="alert">
        {error}
      </p>
    </div>
  )
}
