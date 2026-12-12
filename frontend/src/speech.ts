import { useCallback, useEffect, useRef, useState } from 'react'

type Recognition = {
  lang: string; interimResults: boolean; continuous: boolean
  start: () => void; stop: () => void
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null
  onend: (() => void) | null; onerror: ((e: { error: string }) => void) | null
}

const Ctor: (new () => Recognition) | undefined =
  typeof window === 'undefined' ? undefined : ((window as any).SpeechRecognition ?? (window as any).webkitSpeechRecognition)

export const speechSupported = Boolean(Ctor)

export function useDictation(onFinal: (text: string) => void) {
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState('')
  const rec = useRef<Recognition | null>(null)
  const cb = useRef(onFinal)
  cb.current = onFinal

  const stop = useCallback(() => rec.current?.stop(), [])
  const start = useCallback(() => {
    if (!Ctor) return
    setError('')
    const r = new Ctor()
    r.lang = 'en-US'
    r.interimResults = true
    r.continuous = false
    r.onresult = (e) => {
      let final = '', live = ''
      for (const res of Array.from(e.results)) (res.isFinal ? (final += res[0].transcript) : (live += res[0].transcript))
      setInterim(live)
      if (final) cb.current(final.trim())
    }
    r.onerror = (e) => setError(e.error === 'not-allowed' ? 'Microphone access was denied.' : `Speech recognition stopped (${e.error}).`)
    r.onend = () => { setListening(false); setInterim('') }
    rec.current = r
    r.start()
    setListening(true)
  }, [])
  useEffect(() => () => rec.current?.stop(), [])
  return { listening, interim, error, start, stop }
}

export function speak(text: string) {
  if (!('speechSynthesis' in window)) return
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text)
  u.rate = 1.02
  window.speechSynthesis.speak(u)
}
