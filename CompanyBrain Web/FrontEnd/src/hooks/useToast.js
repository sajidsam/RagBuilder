import { useCallback, useEffect, useRef, useState } from 'react'

export function useToast(durationMs = 2400) {
  const [toast, setToast] = useState({ message: '', visible: false })
  const timerRef = useRef(null)

  const showToast = useCallback(
    (message) => {
      setToast({ message, visible: true })
      if (timerRef.current) clearTimeout(timerRef.current)
      timerRef.current = setTimeout(() => {
        setToast((prev) => ({ ...prev, visible: false }))
      }, durationMs)
    },
    [durationMs],
  )

  useEffect(() => {
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current)
    }
  }, [])

  return { toast, showToast }
}
