import { useEffect, useRef, useState } from 'react'
import { errorMessage } from '../services/api'

// Loads data whenever `key` changes. Each stored result remembers its key, so
// "loading" is DERIVED (stored key differs from wanted key) instead of being set
// inside the effect.
export function useRemote(key, loader) {
  const [result, setResult] = useState({ key: null, data: null, error: '' })
  const loaderRef = useRef(loader)

  useEffect(() => {
    loaderRef.current = loader
  })

  useEffect(() => {
    let cancelled = false
    loaderRef.current()
      .then((data) => !cancelled && setResult({ key, data, error: '' }))
      .catch((err) => !cancelled && setResult({ key, data: null, error: errorMessage(err) }))
    return () => { cancelled = true }
  }, [key])

  const current = result.key === key
  return {
    loading: !current,
    data: current ? result.data : null,
    error: current ? result.error : '',
  }
}
