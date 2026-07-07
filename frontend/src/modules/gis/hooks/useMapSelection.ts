import { useCallback, useState } from 'react'

export function useMapSelection() {
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const [focusedId, setFocusedId] = useState<string | null>(null)

  const toggle = useCallback((id: string, multi = false) => {
    setSelectedIds((prev) => {
      const next = multi ? new Set(prev) : new Set<string>()
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
    setFocusedId(id)
  }, [])

  const clear = useCallback(() => {
    setSelectedIds(new Set())
    setFocusedId(null)
  }, [])

  const isSelected = useCallback((id: string) => selectedIds.has(id), [selectedIds])

  return {
    selectedIds,
    focusedId,
    setFocusedId,
    toggle,
    clear,
    isSelected,
    selectionCount: selectedIds.size,
  }
}
