import { useState } from 'react'
import { api } from '../api'
import type { Config, Project } from '../types'
import DifferPublish from './DifferPublish'
import { Empty, ModeBadge } from './ui'

const SEV = { info: 'text-dim', warn: 'text-warn', fail: 'text-err' } as const

export default function ExperienceView({ project, config, onUpdate, onOpen }: { project: Project; config: Config; onUpdate: (p: Project) => void; onOpen: (id: string) => void }) {
  const { experience: exp, review, publish: pub } = project
  const [view, setView] = useState<'index' | 'preview'>('index')
  const [nonce, setNonce] = useState(0)
  const [difficulty, setDifficulty] = useState(project.brief.difficulty)
  const [theme, setTheme] = useState(project.direction?.theme ?? '')
  const [count, setCount] = useState(project.brief.question_count)
  const [format, setFormat] = useState(exp?.spec.format_key ?? 'duel')
  const [change, setChange] = useState('')
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')

  if (!exp) return <Empty>The experience is still being built.</Empty>

  const video = project.assets.find((a) => a.key === 'promo' && a.url)
  const poster = project.assets.find((a) => a.key === 'thumbnail')?.url ?? undefined
  const changed = format !== exp.spec.format_key || difficulty !== project.brief.difficulty || theme !== project.direction?.theme || count !== project.brief.question_count
  const src = `${view === 'index' ? exp.index_url : exp.preview_url}?v=${nonce}-${exp.bytes}`
  const run = async (name: string, fn: () => Promise<void>) => {
    setBusy(name)
    setError('')
    try { await fn() } catch (e) { setError((e as Error).message) }
    setBusy('')
  }

  return (
    <div className="grid gap-12 lg:grid-cols-[minmax(0,430px)_1fr]">
      <div>
        <div className="mb-4 flex items-center gap-2">
          <button className="chip" aria-pressed={view === 'index'} onClick={() => setView('index')}>Open bit</button>
          <button className="chip" aria-pressed={view === 'preview'} onClick={() => setView('preview')}>Feed preview</button>
          <button className="ml-auto text-sm text-dim hover:text-ink" onClick={() => setNonce((n) => n + 1)}>Restart</button>
        </div>
        <div className="mx-auto w-fit rounded-[44px] border border-line bg-black p-3 shadow-[0_40px_120px_-30px_rgb(196_120_74/.35)]">
          <iframe
            key={src} src={src} title={`${exp.spec.title} ${view === 'index' ? 'experience' : 'feed preview'}`}
            className="block rounded-[32px] bg-base" style={{ width: 390, height: view === 'index' ? 693 : 520, maxWidth: 'calc(100vw - 72px)' }}
          />
        </div>
        <p className="mt-4 text-center font-mono text-[11px] text-faint">
          {view === 'index' ? '390 × 693 · the bit as it opens on a phone' : '390 × 520 · what Differ shows in the feed'}
        </p>
        <div className="mt-4 flex flex-wrap justify-center gap-2">
          <a className="btn h-9 px-4 text-[13px]" href={exp.index_url} target="_blank" rel="noreferrer">Open full screen</a>
          {exp.zip_url && <a className="btn h-9 px-4 text-[13px]" href={exp.zip_url} download>Export bundle (.zip)</a>}
        </div>
      </div>

      <div className="min-w-0 space-y-12">
        {error && <p className="rounded-xl border border-err/40 bg-err/5 px-4 py-3 text-sm text-err">{error}</p>}

        <section>
          <div className="mb-4 flex items-center gap-3 border-b border-line pb-3">
            <h3 className="label">Publish to Differ</h3>
            <ModeBadge mode={pub.mode} />
            {pub.handle && <span className="ml-auto font-mono text-[11px] text-dim">@{pub.handle}</span>}
          </div>
          <DifferPublish project={project} onUpdate={onUpdate} />
        </section>

        {video && (
          <section>
            <h3 className="label mb-4 border-b border-line pb-3">Promo video</h3>
            <div className="flex flex-wrap gap-6">
              <video src={video.url!} poster={poster} controls playsInline preload="metadata" className="aspect-[9/16] w-52 rounded-2xl border border-line bg-black object-cover">
                <track kind="captions" src={video.url!.replace(/\.mp4.*/, '.vtt')} srcLang="en" label="English" default />
              </video>
              <div className="min-w-56 flex-1 text-sm text-dim">
                <p>{String(video.params.duration ?? '')}s vertical cut, {String(video.params.scenes ?? '')} scenes, burned-in captions.</p>
                <p className="mt-2">Stills: {String(video.params.stills_from ?? '')}. Narration: {String(video.params.narration ?? 'none')}. Edit: {video.provider}.</p>
                <p className="mt-4 font-serif text-xl italic text-ink">“{project.script?.scenes[0]?.narration}”</p>
              </div>
            </div>
          </section>
        )}

        {exp.spec.bespoke ? (
          <section>
            <h3 className="label mb-4 border-b border-line pb-3">Ask for a change</h3>
            <p className="mb-3 text-sm text-dim">
              <span className="text-ink">{exp.spec.kind}.</span> {exp.spec.summary}
            </p>
            <textarea className="field" rows={2} maxLength={1000} value={change} onChange={(e) => setChange(e.target.value)} placeholder="Make the ending slower, add sound when it lands…" />
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <button className="btn" disabled={change.trim().length < 2 || busy === 'refine'} onClick={() => run('refine', async () => onOpen((await api.refine(project.id, change.trim())).id))}>
                {busy === 'refine' ? 'Starting…' : 'Rework it'}
              </button>
              <p className="text-sm text-faint">Makes a new version and leaves this one as it is.</p>
            </div>
            {exp.notes.length > 0 && <ul className="mt-4 space-y-1 text-sm text-faint">{exp.notes.map((n) => <li key={n}>— {n}</li>)}</ul>}
          </section>
        ) : (
        <section>
          <h3 className="label mb-4 border-b border-line pb-3">Remix</h3>
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <p className="mb-2 text-sm text-dim">Difficulty</p>
              <div className="flex flex-wrap gap-2">
                {(['easy', 'medium', 'hard'] as const).map((d) => <button key={d} className="chip capitalize" aria-pressed={difficulty === d} onClick={() => setDifficulty(d)}>{d}</button>)}
              </div>
            </div>
            <label>
              <span className="mb-2 block text-sm text-dim">Questions: {count}</span>
              <input type="range" min={5} max={20} value={count} onChange={(e) => setCount(+e.target.value)} className="mt-2 w-full accent-accent" />
            </label>
            <div className="sm:col-span-2">
              <p className="mb-2 text-sm text-dim">How it plays</p>
              <div className="flex flex-wrap gap-2">
                {([['duel', 'Head to head'], ['lineup', 'Line-up'], ['pricetag', 'Price tag']] as const).map(([k, label]) => (
                  <button key={k} className="chip" aria-pressed={format === k} onClick={() => setFormat(k)}>{label}</button>
                ))}
              </div>
            </div>
            <div className="sm:col-span-2">
              <p className="mb-2 text-sm text-dim">Visual style</p>
              <div className="flex flex-wrap gap-2">
                {config.themes.map((t) => (
                  <button key={t.key} className="chip" aria-pressed={theme === t.key} onClick={() => setTheme(t.key)}>
                    <i className="size-3 rounded-full" style={{ background: `linear-gradient(135deg, ${t.palette.bg} 50%, ${t.palette.accent} 50%)` }} />{t.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <button
              className="btn" disabled={!changed || busy === 'remix'}
              onClick={() => run('remix', async () => onOpen((await api.remix(project.id, { difficulty, question_count: count, format, ...(theme !== project.direction?.theme ? { theme } : {}) })).id))}
            >
              {busy === 'remix' ? 'Creating…' : 'Create remix'}
            </button>
            <p className="text-sm text-faint">Makes a new project and leaves this one as it is. For a new topic, start a new idea.</p>
          </div>
        </section>
        )}

        {review && (
          <section>
            <div className="mb-4 flex items-baseline gap-3 border-b border-line pb-3">
              <h3 className="label">Quality review</h3>
              <span className={`ml-auto font-mono text-[11px] uppercase tracking-[.16em] ${review.passed ? 'text-ok' : 'text-err'}`}>
                {review.passed ? `${review.checks.length} checks passed` : `${review.issues.filter((i) => i.severity === 'fail').length} problem(s) found`}
              </span>
            </div>
            <ul className="grid gap-x-8 gap-y-2 text-sm text-dim md:grid-cols-2">
              {review.checks.map((c) => <li key={c} className="flex gap-2"><span className="text-ok">✓</span>{c}</li>)}
            </ul>
            {(review.issues.length > 0 || review.refinements.length > 0) && (
              <ul className="mt-5 space-y-2 text-sm">
                {review.refinements.map((r) => <li key={r} className="text-sand">Refined: {r}</li>)}
                {review.issues.map((i) => <li key={i.message} className={SEV[i.severity]}><span className="label mr-2">{i.area}</span>{i.message}</li>)}
              </ul>
            )}
          </section>
        )}
      </div>
    </div>
  )
}
