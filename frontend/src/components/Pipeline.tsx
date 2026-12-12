import { useState } from 'react'
import { api } from '../api'
import type { Project, Stage } from '../types'
import { ModeBadge } from './ui'

const TAB_FOR: Record<string, string> = {
  visual: 'Direction', direction: 'Direction', research: 'Direction', script: 'Direction',
  media: 'Assets', experience: 'Experience', review: 'Experience', publish: 'Experience',
}
const STATUS: Record<Stage['status'], string> = {
  pending: 'Waiting', running: 'Working', done: 'Done', error: 'Failed', awaiting_approval: 'Needs you',
}
type Tone = 'ok' | 'warn' | 'err' | 'idle' | 'live'
const DOT: Record<Tone, string> = { ok: 'bg-ok', warn: 'bg-warn', err: 'bg-err', idle: 'bg-faint', live: 'pulse bg-accent' }
type Row = { text: string; state: string; tone: Tone }
type View = { heading: string; stats: [string, string | number, string][]; cols: [string, string]; rows: Row[] }

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** What each agent produced, shaped for the result window. */
function view(stage: Stage, p: Project): View {
  const { moodboard: m, direction: d, research: r, script: s, experience: e, review: v, publish: pub } = p
  switch (stage.key) {
    case 'brief':
      return {
        heading: 'Your brief', cols: ['Asked by', 'You said'],
        stats: [['Answers', p.brief.answers.length, 'from the briefing'], ['Idea', p.brief.idea.split(/\s+/).length, 'words'], ['Left open', 4 - Math.min(4, p.brief.answers.length), 'the agents decide']],
        rows: p.brief.answers.length
          ? p.brief.answers.map((a) => ({ text: a.agent, state: a.answer, tone: 'ok' as Tone }))
          : [{ text: p.brief.idea, state: 'Idea', tone: 'ok' }],
      }
    case 'visual':
      return {
        heading: 'Design references', cols: ['Reference', 'Category'],
        stats: [['References', m?.references.length ?? 0, m?.mode === 'live' ? 'from PANO' : 'curated'], ['Principles', m?.principles.length ?? 0, 'extracted'], ['Palettes', m?.references.filter((x) => x.palette.length).length ?? 0, 'sampled']],
        rows: (m?.references ?? []).map((x) => ({ text: x.title, state: cap(x.category), tone: 'ok' as Tone })),
      }
    case 'direction':
      return {
        heading: d?.concept_name ?? 'Creative direction', cols: ['Decision', 'Status'],
        stats: [['Colours', d?.palette.length ?? 0, 'in the palette'], ['Decisions', d?.decisions.length ?? 0, 'with reasons'], ['Typeface', d?.typography.display ?? '—', 'for display']],
        rows: (d?.decisions ?? []).map((x) => ({ text: x, state: 'Decided', tone: 'ok' as Tone })),
      }
    case 'research': {
      const usable = r?.facts.filter((f) => f.confidence !== 'uncertain') ?? []
      return {
        heading: 'Research results', cols: ['Finding', 'Status'],
        stats: [['Usable facts', usable.length, 'traced to a source'], ['Sources', r?.sources.length ?? 0, 'read'], ['Set aside', (r?.facts.length ?? 0) - usable.length, 'could not be traced']],
        rows: (r?.facts ?? []).map((f) => ({
          text: `${f.subject}: ${f.claim}`, state: cap(f.confidence),
          tone: (f.confidence === 'verified' ? 'ok' : f.confidence === 'reported' ? 'warn' : 'err') as Tone,
        })),
      }
    }
    case 'script':
      return {
        heading: 'Script', cols: ['On screen', 'Scene'],
        stats: [['Scenes', s?.scenes.length ?? 0, 'in the promo'], ['Cards', s?.items.length ?? 0, 'with sourced figures'], ['Caption', s?.share_caption.length ?? 0, 'characters']],
        rows: (s?.scenes ?? []).map((x, i) => ({ text: x.on_screen, state: String(i + 1).padStart(2, '0'), tone: 'ok' as Tone })),
      }
    case 'media': {
      const done = p.assets.filter((a) => a.status === 'done').length
      return {
        heading: 'Media', cols: ['Asset', 'Status'],
        stats: [['Ready', done, `of ${p.assets.length}`], ['From fal', p.assets.filter((a) => a.provider === 'fal').length, 'generated'], ['Retries', p.assets.reduce((n, a) => n + Math.max(0, a.attempts - 1), 0), 'needed']],
        rows: p.assets.map((a) => ({
          text: a.role, state: a.status === 'done' ? 'Ready' : a.status === 'error' ? 'Failed' : a.status === 'running' ? 'Generating' : 'Queued',
          tone: (a.status === 'done' ? 'ok' : a.status === 'error' ? 'err' : a.status === 'running' ? 'live' : 'idle') as Tone,
        })),
      }
    }
    case 'experience':
      return {
        heading: e?.spec.title ?? 'The piece', cols: ['Step', 'Status'],
        stats: [['Files', e?.files ?? 0, 'in the bundle'], ['Size', e ? `${Math.round(e.bytes / 1024)} KB` : '—', 'of 20 MB allowed'], ['Repairs', e?.notes.length ?? 0, 'during the build']],
        rows: [...stage.log.map((x) => ({ text: x, state: 'Done', tone: 'ok' as Tone })), ...(e?.notes ?? []).map((x) => ({ text: x, state: 'Fixed', tone: 'warn' as Tone }))],
      }
    case 'review':
      return {
        heading: 'Test results', cols: ['Check', 'Status'],
        stats: [['Checks passed', v?.checks.length ?? 0, 'on this build'], ['Problems', v?.issues.filter((i) => i.severity === 'fail').length ?? 0, 'blocking'], ['Notes', v?.issues.filter((i) => i.severity !== 'fail').length ?? 0, 'worth reading']],
        rows: [
          ...(v?.issues ?? []).map((i) => ({ text: i.message, state: i.severity === 'fail' ? 'Failed' : 'Note', tone: (i.severity === 'fail' ? 'err' : 'warn') as Tone })),
          ...(v?.checks ?? []).map((x) => ({ text: x, state: 'Passed', tone: 'ok' as Tone })),
        ],
      }
    default: {
      const uploaded = pub.status === 'draft' || pub.status === 'posted'
      return {
        heading: 'Publish to Differ', cols: ['Step', 'Status'],
        stats: [['Account', pub.handle ? `@${pub.handle}` : pub.guest ? 'Guest' : '—', pub.handle || pub.guest ? 'on Differ' : 'chosen when you post'], ['Files', e?.files ?? 0, 'to upload'],
          ['State', pub.status === 'posted' ? 'Posted' : pub.status === 'draft' ? 'Draft' : 'Local', pub.status === 'posted' ? 'public by link' : pub.status === 'draft' ? 'private' : 'not uploaded']],
        rows: [
          { text: 'Bundle accepted by Differ’s checker', state: pub.check ? 'Passed' : 'Not run', tone: pub.check ? 'ok' : 'idle' },
          { text: 'Your approval', state: uploaded ? 'Given' : 'Waiting', tone: uploaded ? 'ok' : 'warn' },
          { text: 'Uploaded as a private draft', state: pub.url ? 'Done' : 'Not yet', tone: pub.url ? 'ok' : 'idle' },
          { text: 'Posted publicly', state: pub.status === 'posted' ? 'Done' : 'Not yet', tone: pub.status === 'posted' ? 'ok' : 'idle' },
        ],
      }
    }
  }
}

function headline(p: Project, live: Stage) {
  if (live.status === 'error') return `${live.agent} hit a problem.`
  if (live.status === 'running') return `${live.agent} is working.`
  if (live.status === 'awaiting_approval') return 'Built. Waiting on you.'
  return p.status === 'done' ? 'Everything is done.' : 'The studio is warming up.'
}

const MAX_ROWS = 6

export default function Pipeline({ project, onUpdate, onTab }: { project: Project; onUpdate: (p: Project) => void; onTab: (t: string) => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [picked, setPicked] = useState<string | null>(null)
  const stages = project.stages
  const live =
    stages.find((s) => s.status === 'error') ?? stages.find((s) => s.status === 'running') ??
    stages.find((s) => s.status === 'awaiting_approval') ?? [...stages].reverse().find((s) => s.status === 'done') ?? stages[0]
  const stage = stages.find((s) => s.key === picked) ?? live
  const data = view(stage, project)
  const took = stage.started_at && stage.finished_at ? `${(stage.finished_at - stage.started_at).toFixed(0)}s` : ''
  const backdrop = project.assets.find((a) => a.key === 'hero' && a.status === 'done')?.url
  const settled = stage.status === 'done' || stage.status === 'awaiting_approval'

  const retry = async () => {
    setBusy(true)
    setError('')
    try {
      setPicked(null)
      onUpdate(await api.retry(project.id))
    } catch (e) {
      setError((e as Error).message)
    }
    setBusy(false)
  }

  return (
    <section className="grid gap-8 rounded-[28px] border border-line bg-panel/60 p-5 sm:p-8 lg:grid-cols-[minmax(260px,330px)_minmax(0,1fr)] lg:gap-12 lg:p-10">
      <div className="min-w-0">
        <p className="label label-dot">Agent pipeline</p>
        <h2 className="mt-4 font-serif text-[clamp(32px,3.4vw,44px)] leading-[1.02]">{headline(project, live)}</h2>
        <p className="mt-3 text-sm text-dim">Nine agents, each with one job. Pick one to see what it produced.</p>
        {picked && picked !== live.key && (
          <button className="btn mt-5 h-9 px-4 text-[13px]" onClick={() => setPicked(null)}>Follow the live step</button>
        )}

        <ol className="mt-7">
          {stages.map((s) => {
            const on = s.key === stage.key
            const idle = s.status === 'pending'
            return (
              <li key={s.key} className="relative border-t border-line last:border-b">
                {on && (
                  <span className="absolute inset-x-0 -top-px h-px bg-white/20">
                    <span className={`block h-full bg-accent ${s.status === 'running' ? 'pulse w-1/2' : idle ? 'w-0' : 'w-full'}`} />
                  </span>
                )}
                <button
                  className={`flex w-full items-center gap-3 py-3.5 text-left text-[15px] transition-colors ${on ? 'text-ink' : idle ? 'text-faint hover:text-dim' : 'text-dim hover:text-ink'}`}
                  aria-current={on ? 'step' : undefined} onClick={() => setPicked(s.key)}
                >
                  <span className={on ? 'font-medium' : ''}>{s.agent}</span>
                  <span className="ml-auto flex items-center gap-2 font-mono text-[11px] text-faint">
                    {s.status !== 'pending' && s.status !== 'done' && STATUS[s.status]}
                    {s.status !== 'pending' && (
                      <i className={`size-1.5 rounded-full ${DOT[s.status === 'running' ? 'live' : s.status === 'error' ? 'err' : s.status === 'awaiting_approval' ? 'warn' : 'ok']}`} />
                    )}
                  </span>
                </button>
                {on && (
                  <p className="-mt-1 pb-4 text-sm leading-relaxed text-dim">
                    {s.status === 'error' ? s.error : s.status === 'running' ? s.log.at(-1) ?? s.description : s.detail || s.description}
                  </p>
                )}
              </li>
            )
          })}
        </ol>
      </div>

      <div
        className="relative grid min-h-[420px] place-items-center overflow-hidden rounded-2xl bg-cover bg-center p-2.5 sm:p-8 lg:min-h-[620px]"
        style={{ backgroundImage: backdrop ? `url("${backdrop}")` : 'radial-gradient(120% 90% at 70% 0%, #6b4a33 0%, #2a1e17 42%, #0f0d0c 100%)' }}
      >
        <span className="absolute inset-0 bg-gradient-to-b from-black/10 via-black/25 to-black/70" aria-hidden="true" />
        <div className="relative w-full max-w-[600px] overflow-hidden rounded-xl border border-white/10 bg-[#131312]/85 shadow-[0_40px_80px_-20px_rgb(0_0_0/.8)] backdrop-blur-xl">
          <header className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-white/10 px-4 py-3">
            <i className={`size-2.5 rounded-full ${DOT[stage.status === 'running' ? 'live' : stage.status === 'error' ? 'err' : stage.status === 'pending' ? 'idle' : 'ok']}`} />
            <span className="text-sm font-medium">{stage.agent}</span>
            <span className="rounded-full border border-white/10 px-2 py-0.5 font-mono text-[10.5px] text-dim">{stage.tool}</span>
            <ModeBadge mode={stage.status === 'pending' ? null : stage.mode} />
            <span className="ml-auto font-mono text-[11px] text-faint">{STATUS[stage.status]}{took && settled ? ` · ${took}` : ''}</span>
          </header>

          <div className="p-4 sm:p-5">
            {stage.status === 'pending' && (
              <p className="py-14 text-center text-sm text-dim">{stage.agent} starts when the agents before it are done.<br />{stage.description}</p>
            )}

            {stage.status === 'running' && (
              <>
                <h3 className="text-[15px] font-medium">{stage.description}</h3>
                <ul className="mt-4 space-y-px overflow-hidden rounded-lg">
                  {(stage.log.length ? stage.log.slice(-MAX_ROWS) : ['Starting…']).map((line, i, all) => (
                    <li key={i} className="flex items-center gap-3 bg-white/[.04] px-3 py-2.5 text-[13px] text-dim">
                      <i className={`size-1.5 shrink-0 rounded-full ${i === all.length - 1 ? DOT.live : DOT.ok}`} />
                      <span className="min-w-0 truncate">{line}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}

            {stage.status === 'error' && (
              <div className="py-6">
                <h3 className="text-[15px] font-medium text-err">This step did not finish</h3>
                <p className="mt-2 text-sm leading-relaxed text-dim">{stage.error}</p>
                <button className="btn btn-primary mt-5 h-10 px-5 text-[13px]" disabled={busy} onClick={retry}>{busy ? 'Retrying…' : 'Retry from here'}</button>
                {error && <p className="mt-3 text-sm text-err">{error}</p>}
              </div>
            )}

            {settled && (
              <>
                <h3 className="text-[15px] font-medium">{data.heading}</h3>
                <div className="mt-4 grid gap-2 sm:grid-cols-3">
                  {data.stats.map(([label, value, sub]) => (
                    <div key={label} className="flex min-w-0 items-baseline gap-3 rounded-lg bg-white/[.05] px-3 py-2.5 sm:block sm:p-3">
                      <p className="text-[12px] text-dim sm:truncate">{label}</p>
                      <p className={`ml-auto truncate leading-tight sm:mt-1 ${String(value).length > 7 ? 'text-[17px]' : 'text-[20px] sm:text-[26px]'}`}>{value}</p>
                      <p className="hidden truncate text-[11px] text-faint sm:mt-1.5 sm:block">{sub}</p>
                    </div>
                  ))}
                </div>
                {data.rows.length > 0 && (
                  <div className="mt-4 text-[13px]">
                    <div className="flex justify-between rounded-md bg-white/[.06] px-3 py-2 text-[12px] text-dim">
                      <span>{data.cols[0]}</span><span>{data.cols[1]}</span>
                    </div>
                    <ul>
                      {data.rows.slice(0, MAX_ROWS).map((row, i) => (
                        <li key={i} className="flex items-center gap-4 border-b border-white/[.06] px-3 py-2.5 last:border-0">
                          <span className="min-w-0 flex-1 truncate text-dim" title={row.text}>{row.text}</span>
                          <span className="flex max-w-[45%] shrink-0 items-center gap-2 truncate text-dim">
                            <i className={`size-1.5 shrink-0 rounded-full ${DOT[row.tone]}`} /><span className="truncate">{row.state}</span>
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px]">
                  {TAB_FOR[stage.key] && (
                    <button className="btn h-9 px-4 text-[13px]" onClick={() => onTab(TAB_FOR[stage.key])}>
                      {stage.status === 'awaiting_approval' ? 'Review and approve' : `Open in ${TAB_FOR[stage.key]}`}
                    </button>
                  )}
                  {data.rows.length > MAX_ROWS && <span className="text-faint">+ {data.rows.length - MAX_ROWS} more</span>}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}
