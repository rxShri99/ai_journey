import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { speechSupported, useDictation } from '../speech'
import type { Brief, BriefingQuestion, Config, Project } from '../types'
import DifferConnect from './DifferConnect'
import DifferPublish from './DifferPublish'
import { ModeBadge } from './ui'

type Msg = { role: 'you' | 'vybe'; text?: string; projectId?: string; agent?: string; tool?: string; question?: BriefingQuestion }
type Pending = { idea: string; questions: BriefingQuestion[]; index: number; brief: Partial<Brief> }

const FORMAT_WORDS: [RegExp, Brief['format']][] = [
  [/line.?up|rank|order/, 'lineup'],
  [/price.?tag|guess|figure/, 'pricetag'],
  [/head.?to.?head|duel|versus|higher|bigger/, 'duel'],
]
const parseFormat = (t: string) => FORMAT_WORDS.find(([re]) => re.test(t.toLowerCase()))?.[1]

const KEY = 'vybe-chat'
const GREETING: Msg = {
  role: 'vybe',
  text: 'What’s your next big idea? Describe it and I’ll design it, research it, make the media and build something people can open, touch and pass on.',
}
const load = (): Msg[] => {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? '')
    return Array.isArray(saved) && saved.length ? saved : [GREETING]
  } catch {
    return [GREETING]
  }
}

/** Follow-ups that change an existing experience rather than start a new one. */
function parseRemix(text: string, config: Config) {
  const t = text.toLowerCase()
  const out: { difficulty?: string; theme?: string; question_count?: number; format?: string } = {}
  const f = parseFormat(t)
  if (f) out.format = f
  const d = t.match(/\b(easy|easier|medium|hard|harder)\b/)?.[1]
  if (d) out.difficulty = d.startsWith('eas') ? 'easy' : d.startsWith('hard') ? 'hard' : 'medium'
  const n = t.match(/\b(\d{1,2})\s*(questions|rounds|duels)\b/)?.[1]
  if (n) out.question_count = Math.max(5, Math.min(20, +n))
  const theme = config.themes.find((th) => th.label.toLowerCase().split(' ').some((w) => t.includes(w)) || t.includes(th.key))
  if (theme) out.theme = theme.key
  return Object.keys(out).length && text.length < 80 ? out : null
}

function useWide() {
  const query = '(min-width: 1024px)'
  const [wide, setWide] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const mq = window.matchMedia(query)
    const on = () => setWide(mq.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])
  return wide
}

const describe = (exp: NonNullable<Project['experience']>) =>
  exp.spec.bespoke
    ? `${exp.spec.kind.charAt(0).toUpperCase() + exp.spec.kind.slice(1)}. ${exp.spec.summary}`
    : `${exp.spec.question_count} questions, ${exp.spec.difficulty}, ${exp.spec.items.length} sourced cards. ${exp.spec.format}.`

function PreviewPanel({ project, onUpdate, onOpen }: { project: Project; onUpdate: (p: Project) => void; onOpen: (id: string) => void }) {
  const exp = project.experience!
  const [run, setRun] = useState(0)
  const [publishing, setPublishing] = useState(false)
  const [scale, setScale] = useState(1)
  const slot = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = slot.current
    if (!el) return
    const fit = () => setScale(Math.max(0.3, Math.min(1, el.clientHeight / 713, el.clientWidth / 410)))
    fit()
    const observer = new ResizeObserver(fit)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])
  const pub = project.publish
  const showPublish = publishing || pub.status === 'draft' || pub.status === 'posted' || pub.status === 'error'
  return (
    <motion.aside
      key={project.id} initial={{ opacity: 0, x: 36 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.45, ease: [0.2, 0.9, 0.2, 1] }}
      className="sticky top-4 flex h-[calc(100dvh-6.5rem)] min-w-0 flex-col gap-4 self-start overflow-y-auto pb-2 [scrollbar-width:none]"
      aria-label={`${exp.spec.title} preview`}
    >
      <div className="flex items-end justify-between gap-4">
        <div className="min-w-0">
          <p className="label label-dot">Live preview</p>
          <h2 className="mt-2 truncate font-serif text-[34px] leading-none">{exp.spec.title}</h2>
        </div>
        <button className="shrink-0 text-sm text-dim underline decoration-line underline-offset-4 hover:text-ink" onClick={() => setRun((n) => n + 1)}>Restart</button>
      </div>

      <div ref={slot} className="grid min-h-[320px] flex-1 place-items-center overflow-hidden">
        {/* The piece always gets a 390×693 phone viewport; the whole phone is scaled to fit the space. */}
        <div style={{ width: Math.floor(410 * scale), height: Math.floor(713 * scale) }} className="drop-shadow-[0_30px_50px_rgb(196_120_74/.18)]">
          <div className="origin-top-left rounded-[40px] border border-line bg-black p-2.5" style={{ width: 410, height: 713, transform: `scale(${scale})` }}>
            <iframe
              key={`${project.id}-${exp.bytes}-${run}`} src={`${exp.index_url}?v=${exp.bytes}-${run}`} title={`${exp.spec.title} experience`}
              allow="autoplay; web-share; clipboard-write" className="block size-full rounded-[30px] border-0 bg-base"
            />
          </div>
        </div>
      </div>

      {showPublish ? (
        <div className="card p-4">
          <DifferPublish project={project} onUpdate={onUpdate} />
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          <button className="btn btn-primary h-10 px-4 text-[13px]" onClick={() => setPublishing(true)}>
            Post to Differ
          </button>
          {exp.zip_url && <a className="btn h-10 px-4 text-[13px]" href={exp.zip_url} download>Export (.zip)</a>}
          <a className="btn h-10 px-4 text-[13px]" href={exp.index_url} target="_blank" rel="noreferrer">Full screen</a>
          <button className="btn h-10 px-4 text-[13px]" onClick={() => onOpen(project.id)}>Studio</button>
        </div>
      )}
    </motion.aside>
  )
}

type MessageProps = {
  id: string; onOpen: (id: string) => void
  split: boolean; shown: boolean; latest?: Project; onReady: (p: Project) => void; onShow: () => void
}

function ProjectMessage({ id, onOpen, split, shown, latest, onReady, onShow }: MessageProps) {
  const [project, setProject] = useState<Project | null>(null)
  const [error, setError] = useState('')
  const [publishing, setPublishing] = useState(false)
  const timer = useRef(0)

  const watch = (p: Project) => {
    setProject(p)
    clearTimeout(timer.current)
    const active = p.status === 'queued' || p.status === 'running' || p.publish.status === 'publishing'
    if (active) timer.current = window.setTimeout(poll, 700)
  }
  const poll = () => api.project(id).then(watch).catch((e) => setError((e as Error).message))
  useEffect(() => {
    poll()
    return () => clearTimeout(timer.current)
  }, [id])

  const finished = project?.status === 'done' && project.experience ? project : null
  useEffect(() => {
    if (finished) onReady(finished)
  }, [finished])

  if (error && !project) return <p className="text-sm text-err">{error}</p>
  if (!project) return <p className="label">Starting…</p>

  const exp = project.experience
  const done = project.status === 'done' && exp
  const draft = (latest ?? project).publish
  const failed = project.stages.find((s) => s.status === 'error')
  const visible = project.stages.filter((s) => s.status !== 'pending')

  return (
    <div className="space-y-5">
      {!done && (
        <ul className="space-y-2">
          {visible.map((s) => (
            <li key={s.key} className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
              <i className={`size-2 shrink-0 rounded-full ${s.status === 'running' ? 'pulse bg-accent' : s.status === 'error' ? 'bg-err' : 'bg-ok'}`} />
              <span className="font-medium">{s.agent}</span>
              <span className="font-mono text-[11px] text-faint">{s.tool}</span>
              <ModeBadge mode={s.mode} />
              <span className="basis-full pl-5 text-dim sm:basis-auto sm:pl-0">
                {s.status === 'running' ? s.log.at(-1) ?? s.description : s.status === 'error' ? s.error : s.detail}
              </span>
            </li>
          ))}
        </ul>
      )}
      {failed && (
        <button className="btn h-9 px-4 text-[13px]" onClick={() => api.retry(id).then(watch).catch((e) => setError((e as Error).message))}>
          Retry from {failed.agent}
        </button>
      )}
      {error && <p className="text-sm text-err">{error}</p>}
      {project.notices.map((n) => <p key={n} className="text-sm text-warn">{n}</p>)}

      {done && exp && split && (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <div className="min-w-0 flex-1 basis-64">
            <p className="font-serif text-3xl leading-none">{exp.spec.title}</p>
            <p className="mt-2 text-sm text-dim">{describe(exp)}</p>
            {draft.status === 'draft' && <p className="mt-2 text-sm text-ok">Saved to Differ as a draft.</p>}
            {draft.status === 'posted' && <p className="mt-2 text-sm text-ok">Posted on Differ.</p>}
          </div>
          {shown ? (
            <span className="label flex items-center gap-2 text-dim"><i className="size-1.5 rounded-full bg-accent" />Open on the right</span>
          ) : (
            <button className="btn h-9 px-4 text-[13px]" onClick={onShow}>Show this one</button>
          )}
        </div>
      )}

      {done && exp && !split && (
        <div className="grid gap-6 md:grid-cols-[auto_1fr]">
          <div className="mx-auto w-fit rounded-[36px] border border-line bg-black p-2.5">
            <iframe
              src={`${exp.index_url}?v=${exp.bytes}`} title={`${exp.spec.title} experience`}
              className="block rounded-[28px] bg-base" style={{ width: 300, height: 533, maxWidth: 'calc(100vw - 96px)' }}
            />
          </div>
          <div className="min-w-0">
            <p className="font-serif text-4xl leading-none">{exp.spec.title}</p>
            {exp.spec.bespoke ? (
              <p className="mt-2 text-sm text-dim">
                <span className="text-ink">{exp.spec.kind.charAt(0).toUpperCase() + exp.spec.kind.slice(1)}.</span> {exp.spec.summary} Try it here, then tell me what to change and I’ll rework it.
              </p>
            ) : (
              <p className="mt-2 text-sm text-dim">
                {exp.spec.question_count} questions, {exp.spec.difficulty}, {exp.spec.items.length} sourced cards. {exp.spec.format}.
                Play it here, or say “make it harder”, “15 questions” or “make it a line-up” to remix it.
              </p>
            )}
            <div className="mt-4 flex flex-wrap gap-2">
              {exp.zip_url && <a className="btn h-10 px-4 text-[13px]" href={exp.zip_url} download>Export bundle (.zip)</a>}
              <a className="btn h-10 px-4 text-[13px]" href={exp.index_url} target="_blank" rel="noreferrer">Open full screen</a>
              <button className="btn h-10 px-4 text-[13px]" onClick={() => onOpen(id)}>Open in studio</button>
            </div>
            <div className="mt-5 border-t border-line pt-5">
              {publishing || ['draft', 'posted', 'error'].includes(project.publish.status) ? (
                <DifferPublish project={project} onUpdate={watch} />
              ) : (
                <button className="btn btn-primary" onClick={() => setPublishing(true)}>
                  Post to Differ
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default function Chat({ config, onOpen }: { config: Config; onOpen: (id: string) => void }) {
  const [msgs, setMsgs] = useState<Msg[]>(load)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [pending, setPending] = useState<Pending | null>(null)
  const [ready, setReady] = useState<Record<string, Project>>({})
  const [shownId, setShownId] = useState<string | null>(null)
  const wide = useWide()
  const end = useRef<HTMLDivElement>(null)
  const mic = useDictation((t) => setText((v) => (v ? `${v.trimEnd()} ${t}` : t)))

  useEffect(() => {
    sessionStorage.setItem(KEY, JSON.stringify(msgs))
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [msgs])

  const say = (m: Msg) => setMsgs((all) => [...all, m])
  const lastProject = [...msgs].reverse().find((m) => m.projectId)?.projectId

  const ask = (q: BriefingQuestion) => say({ role: 'vybe', agent: q.agent, tool: q.tool, text: q.question, question: q })

  const create = async (brief: Partial<Brief>) => {
    setPending(null)
    setBusy(true)
    try {
      const p = await api.create(brief)
      say({ role: 'vybe', text: brief.answers?.length ? 'That’s what we needed. The team is on it.' : 'On it. The team will make the calls.', projectId: p.id })
    } catch (e) {
      say({ role: 'vybe', text: `That didn’t start: ${(e as Error).message}` })
    }
    setBusy(false)
  }

  const answer = (label: string, value?: string) => {
    if (!pending || busy) return
    const q = pending.questions[pending.index]
    const picked = q.field === 'format' ? value ?? parseFormat(label) ?? 'auto' : value ?? label
    const brief: Partial<Brief> = {
      ...pending.brief,
      [q.field]: picked,
      answers: [...(pending.brief.answers ?? []), { agent: q.agent, question: q.question, answer: label }],
    }
    say({ role: 'you', text: label })
    const next = pending.questions[pending.index + 1]
    if (!next) return void create(brief)
    setPending({ ...pending, index: pending.index + 1, brief })
    ask(next)
  }

  const send = async (raw: string) => {
    const message = raw.trim()
    if (message.length < 2 || busy) return
    setText('')
    if (pending) return answer(message)
    if (message.length < 3) return
    setBusy(true)
    say({ role: 'you', text: message })
    try {
      const intent = lastProject ? (await api.intent(lastProject, message).catch(() => ({ intent: 'new' as const }))).intent : 'new'
      const remix = intent === 'template' ? parseRemix(message, config) : null
      if (intent === 'change' && lastProject) {
        const p = await api.refine(lastProject, message)
        say({ role: 'vybe', text: 'Reworking it. The earlier version stays as it is.', projectId: p.id })
      } else if (remix && lastProject) {
        const p = await api.remix(lastProject, remix)
        say({ role: 'vybe', text: 'Remixing it. The original stays as it is.', projectId: p.id })
      } else {
        const b = await api.briefing(message)
        say({ role: 'vybe', text: 'Good. Before anyone starts, four of us each need one thing from you.' })
        setPending({ idea: message, questions: b.questions, index: 0, brief: { idea: message } })
        ask(b.questions[0])
      }
    } catch (e) {
      say({ role: 'vybe', text: `That didn’t start: ${(e as Error).message}` })
    }
    setBusy(false)
  }

  const fresh = msgs.length === 1
  const newestReady = [...msgs].reverse().find((m) => m.projectId && ready[m.projectId])?.projectId
  const demo = ready[shownId && ready[shownId] ? shownId : newestReady ?? '']
  const split = wide && Boolean(demo)
  const onReady = (p: Project) => {
    setReady((all) => {
      if (!all[p.id]) setShownId(p.id)
      return { ...all, [p.id]: p }
    })
  }

  return (
    <main className={split ? 'grid w-full flex-1 gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(380px,460px)]' : 'mx-auto flex w-full max-w-3xl flex-1 flex-col'}>
      <div className="flex min-w-0 flex-col">
      <div className="flex-1 space-y-8 pb-8 pt-8">
        {msgs.map((m, i) =>
          m.role === 'you' ? (
            <p key={i} className="ml-auto w-fit max-w-[85%] rounded-3xl rounded-br-md bg-raised px-5 py-3">{m.text}</p>
          ) : (
            <div key={i}>
              <p className="label mb-2 flex items-center gap-2 text-accent">
                {m.agent ?? 'VYBE'}
                {m.tool && <span className="rounded-full border border-line px-2 py-0.5 normal-case tracking-normal text-faint">{m.tool}</span>}
              </p>
              {m.text && (
                <p className={i === 0 ? 'font-serif text-[clamp(30px,4.4vw,46px)] leading-[1.02]' : m.question ? 'font-serif text-[26px] leading-tight' : 'text-dim'}>{m.text}</p>
              )}
              {m.question && (
                <div className="mt-4 grid gap-2 sm:grid-cols-3">
                  {m.question.options.map((o) => {
                    const live = pending?.questions[pending.index]?.id === m.question!.id && i === msgs.length - 1
                    return (
                      <button
                        key={o.label} disabled={!live || busy} onClick={() => answer(o.label, o.value)}
                        className="rounded-2xl border border-line p-4 text-left transition enabled:hover:border-accent enabled:hover:bg-accent/[.06] disabled:opacity-40"
                      >
                        <span className="block font-medium">{o.label}</span>
                        {o.hint && <span className="mt-1 block text-sm leading-snug text-dim">{o.hint}</span>}
                      </button>
                    )
                  })}
                </div>
              )}
              {m.question && pending && i === msgs.length - 1 && (
                <p className="mt-3 text-sm text-faint">
                  Or type your own answer below.{' '}
                  <button className="underline underline-offset-4 hover:text-ink" disabled={busy} onClick={() => create(pending.brief)}>
                    Skip the rest, you decide
                  </button>
                </p>
              )}
              {m.projectId && (
                <div className="card mt-4 p-5">
                  <ProjectMessage
                    id={m.projectId} onOpen={onOpen} split={split} shown={demo?.id === m.projectId} latest={ready[m.projectId]}
                    onReady={onReady} onShow={() => setShownId(m.projectId!)}
                  />
                </div>
              )}
            </div>
          ),
        )}
        {fresh && <DifferConnect />}
        {fresh && (
          <div className="grid gap-2">
            {config.examples.map((ex) => (
              <button key={ex} onClick={() => send(ex)} className="rounded-2xl border border-line px-4 py-3 text-left text-sm text-dim transition hover:border-faint hover:text-ink">
                {ex}
              </button>
            ))}
          </div>
        )}
        <div ref={end} />
      </div>

      <div className="sticky bottom-0 z-[1] -mx-2 bg-gradient-to-t from-base via-base/95 to-transparent px-2 pb-5 pt-10">
        <form
          className="card flex items-end gap-2 p-2.5"
          onSubmit={(e) => {
            e.preventDefault()
            send(text)
          }}
        >
          <label htmlFor="prompt" className="sr-only">Describe your idea</label>
          <textarea
            id="prompt" rows={1} value={mic.listening && mic.interim ? `${text} ${mic.interim}`.trim() : text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                send(text)
              }
            }}
            placeholder={pending ? 'Or answer in your own words…' : lastProject ? 'Ask for a change, or describe a new idea…' : 'Describe your idea…'}
            className="max-h-40 min-h-11 flex-1 resize-none bg-transparent px-3 py-2.5 placeholder:text-faint focus:outline-none"
            style={{ fieldSizing: 'content' } as React.CSSProperties}
          />
          {speechSupported && (
            <button type="button" className="btn size-11 shrink-0 p-0" onClick={mic.listening ? mic.stop : mic.start} aria-label={mic.listening ? 'Stop dictation' : 'Dictate'} aria-pressed={mic.listening}>
              <i className={`size-2.5 rounded-full ${mic.listening ? 'pulse bg-err' : 'bg-accent'}`} />
            </button>
          )}
          <button className="btn btn-primary shrink-0" disabled={busy || text.trim().length < 2}>Send</button>
        </form>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 px-2 font-mono text-[11px] text-faint">
          {mic.error && <span className="text-err">{mic.error}</span>}
          {Object.entries(config.integrations).map(([k, i]) => (
            <span key={k} className="flex items-center gap-1.5" title={i.mode === 'live' ? i.note : `Mock. Set ${i.note} to go live.`}>
              <i className={`size-1.5 rounded-full ${i.mode === 'live' ? 'bg-ok' : 'bg-warn'}`} />{i.name}
            </span>
          ))}
          {!fresh && (
            <button className="ml-auto underline-offset-4 hover:text-ink hover:underline" onClick={() => { setPending(null); setReady({}); setShownId(null); setMsgs([GREETING]) }}>New chat</button>
          )}
        </div>
      </div>
      </div>
      {split && demo && <PreviewPanel project={demo} onUpdate={(p) => setReady((all) => ({ ...all, [p.id]: p }))} onOpen={onOpen} />}
    </main>
  )
}
