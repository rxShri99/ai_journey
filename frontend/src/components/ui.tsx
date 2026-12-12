import type { Mode } from '../types'

export function ModeBadge({ mode }: { mode: Mode | null | undefined }) {
  if (!mode) return null
  const live = mode === 'live'
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 font-mono text-[10px] uppercase tracking-[.16em] ${
        live ? 'bg-ok/10 text-ok' : 'bg-warn/10 text-warn'
      }`}
    >
      <i className={`size-1.5 rounded-full ${live ? 'bg-ok' : 'bg-warn'}`} />
      {mode}
    </span>
  )
}

export function Section({ title, aside, children }: { title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="mt-14 first:mt-0">
      <div className="mb-5 flex items-baseline justify-between gap-4 border-b border-line pb-3">
        <h3 className="label">{title}</h3>
        {aside}
      </div>
      {children}
    </section>
  )
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="py-24 text-center font-serif text-2xl italic text-faint">{children}</p>
}
