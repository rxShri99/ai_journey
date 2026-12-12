import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { DifferAccount } from '../types'

const INSTALL = 'https://github.com/sky-valley/differ-plugin#install'

/** Onboarding step: shows which Differ account this machine posts as, and pairs one when there is none. */
export default function DifferConnect({ onAccount, bare }: { onAccount?: (account: DifferAccount) => void; bare?: boolean }) {
  const [account, setAccount] = useState<DifferAccount | null>(null)
  const [pairing, setPairing] = useState<DifferAccount | null>(null)
  const [left, setLeft] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const timer = useRef(0)

  const settle = (a: DifferAccount) => {
    setAccount(a)
    onAccount?.(a)
    if (a.state === 'connected') setPairing(null)
  }
  const disconnect = async () => {
    setBusy(true)
    setError('')
    try {
      settle(await api.differDisconnect())
    } catch (e) {
      setError((e as Error).message)
    }
    setBusy(false)
  }

  useEffect(() => {
    api.differ().then(settle).catch(() => setAccount({ state: 'unreachable' }))
    return () => clearTimeout(timer.current)
  }, [])

  // While a link is waiting for approval: count down, and ask Differ again no sooner than it allows.
  useEffect(() => {
    if (!pairing) return
    const started = Date.now()
    const total = pairing.expires_in ?? 600
    setLeft(total)
    const tick = window.setInterval(() => setLeft(Math.max(0, total - Math.round((Date.now() - started) / 1000))), 1000)
    const poll = (after: number) => {
      timer.current = window.setTimeout(async () => {
        if (Date.now() - started > total * 1000) return
        try {
          const a = await api.differ()
          if (a.state === 'connected') return settle(a)
          poll(Math.max(5, a.retry_after ?? 5))
        } catch {
          poll(10)
        }
      }, after * 1000)
    }
    poll(Math.max(5, pairing.retry_after ?? 5))
    return () => {
      clearInterval(tick)
      clearTimeout(timer.current)
    }
  }, [pairing])

  const connect = async () => {
    setBusy(true)
    setError('')
    try {
      const a = await api.differConnect()
      if (a.state === 'connected') settle({ ...a, available: true })
      else {
        setPairing(a)
        if (a.url) window.open(a.url, '_blank', 'noopener')
      }
    } catch (e) {
      setError((e as Error).message)
    }
    setBusy(false)
  }

  if (!account) return null
  const expired = Boolean(pairing) && left === 0

  return (
    <section className={bare ? '' : 'card p-5'} aria-label="Differ account">
      <p className="label label-dot">Differ</p>
      {account.state === 'connected' && (
        <p className="mt-3 text-dim">
          Connected as <span className="font-medium text-ink">@{account.handle}</span>. What you make here can be saved to that account as a draft or posted.{' '}
          <button className="text-sm underline decoration-line underline-offset-4 hover:text-ink" disabled={busy} onClick={disconnect}>
            {busy ? 'Disconnecting…' : 'Disconnect'}
          </button>
        </p>
      )}

      {account.state !== 'connected' && !pairing && (
        <>
          <p className="mt-3 text-dim">
            {account.state === 'unavailable'
              ? 'Differ is not set up on this VYBE server, so pieces can be exported but not posted.'
              : account.state === 'unreachable'
                ? 'The Differ account could not be checked just now.'
                : 'Connect your Differ account to post what you make as yourself. Without it you can still post as a guest, or export.'}
          </p>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            {account.state === 'unavailable' ? (
              <a className="btn h-10 px-4 text-[13px]" href={INSTALL} target="_blank" rel="noreferrer">How to install it</a>
            ) : (
              <button className="btn btn-primary h-10 px-4 text-[13px]" disabled={busy} onClick={connect}>{busy ? 'Starting…' : 'Connect Differ'}</button>
            )}
          </div>
        </>
      )}

      {pairing && !expired && (
        <div className="mt-3">
          <p className="text-dim">Approve this connection on Differ: sign in, check the code matches, and select Allow.</p>
          <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-3">
            <div>
              <p className="label">Code</p>
              <p className="mt-1 font-mono text-2xl tracking-[.18em]">{pairing.code}</p>
            </div>
            <a className="btn btn-primary h-10 px-4 text-[13px]" href={pairing.url} target="_blank" rel="noreferrer">Open the approval page</a>
            <span className="flex items-center gap-2 font-mono text-[12px] text-faint">
              <i className="pulse size-1.5 rounded-full bg-accent" />Waiting for approval · {Math.floor(left / 60)}:{String(left % 60).padStart(2, '0')} left
            </span>
          </div>
        </div>
      )}

      {expired && (
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <p className="text-dim">That link expired before it was approved.</p>
          <button className="btn h-10 px-4 text-[13px]" disabled={busy} onClick={connect}>Get a fresh link</button>
        </div>
      )}
      {error && <p className="mt-3 text-sm text-err">{error}</p>}
    </section>
  )
}
