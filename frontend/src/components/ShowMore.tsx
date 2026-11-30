import { useState, type ReactNode } from 'react'

interface ShowMoreProps<T> {
  items: T[]
  initial: number
  render: (visible: T[]) => ReactNode
}

/** Pokazuje pierwsze `initial` elementów i przycisk „Pokaż wszystkie” dla długich list. */
export function ShowMore<T>({ items, initial, render }: ShowMoreProps<T>) {
  const [expanded, setExpanded] = useState(false)
  const visible = expanded ? items : items.slice(0, initial)
  const hidden = items.length - initial

  return (
    <>
      {render(visible)}
      {hidden > 0 && (
        <button
          type="button"
          className="btn-text show-more"
          aria-expanded={expanded}
          onClick={() => setExpanded((v) => !v)}
        >
          {expanded ? 'Pokaż mniej' : `Pokaż wszystkie (${items.length})`}
        </button>
      )}
    </>
  )
}
