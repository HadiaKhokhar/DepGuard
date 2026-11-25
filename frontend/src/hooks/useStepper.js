import { useEffect, useState } from 'react'

// Controls replay of a recorded list of `total` algorithm steps.
export function useStepper(total) {
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [delay, setDelay] = useState(700)
  const last = Math.max(0, total - 1)
  const running = playing && index < last

  useEffect(() => {
    if (!running) return undefined
    const timer = setInterval(() => setIndex((i) => Math.min(i + 1, last)), delay)
    return () => clearInterval(timer)
  }, [running, delay, last])

  const go = (i) => {
    setPlaying(false)
    setIndex(Math.max(0, Math.min(i, last)))
  }
  const toggle = () => {
    if (running) {
      setPlaying(false)
      return
    }
    if (index >= last) setIndex(0)
    setPlaying(true)
  }
  return { index, last, running, delay, setDelay, go, toggle }
}
