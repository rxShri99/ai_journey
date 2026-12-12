import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { Config, Project } from '../types'
import AssetStudio from './AssetStudio'
import DirectionView from './DirectionView'
import ExperienceView from './ExperienceView'
import Pipeline from './Pipeline'

const TABS = ['Pipeline', 'Direction', 'Assets', 'Experience'] as const
type Tab = (typeof TABS)[number]

const active = (p: Project) =>
  p.status === 'queued' || p.status === 'running' || p.publish.status === 'publishing' || p.assets.some((a) => a.status === 'running')

export default function Workspace({ id, config, onOpen }: { id: string; config: Config; onOpen: (id: string | null) => void }) {
  const [project, setProject] = useState<Project | null>(null)
  const [tab, setTab] = useState<Tab>('Pipeline')
  const [error, setError] = useState('')
  const timer = useRef(0)

  useEffect(() => {
    let alive = true
    const tick = async () => {
      try {
        const p = await api.project(id)
        if (!alive) return
        setProject(p)
        setError('')
        if (active(p)) timer.current = window.setTimeout(tick, 700)
      } catch (e) {
        if (!alive) return
        setError((e as Error).message)
      }
    }
    tick()
    return () => {
      alive = false
      clearTimeout(timer.current)
    }
  }, [id])

  const update = (p: Project) => {
    setProject(p)
    clearTimeout(timer.current)
    const tick = async () => {
      const next = await api.project(id).catch(() => null)
      if (!next) return
      setProject(next)
      if (active(next)) timer.current = window.setTimeout(tick, 700)
    }
    if (active(p)) timer.current = window.setTimeout(tick, 500)
  }

  if (error && !project) return <p className="card mt-10 p-6 text-err">{error}</p>
  if (!project) return <p className="label mt-20">Loading…</p>

  const ready: Record<Tab, boolean> = {
    Pipeline: true,
    Direction: Boolean(project.moodboard),
    Assets: project.assets.length > 0,
    Experience: Boolean(project.experience),
  }
  const title = project.direction?.concept_name

  return (
    <main className="flex-1 pb-24">
      <div className="pt-6">
        <p className="label text-accent">
          {project.remix_of ? (
            <>Remix of <button className="underline underline-offset-4" onClick={() => onOpen(project.remix_of)}>{project.remix_of}</button></>
          ) : 'Project'}
        </p>
        <h1 className="mt-3 font-serif text-[clamp(40px,6vw,76px)] leading-[.92] tracking-tight">
          {title ?? <span className="text-faint">Finding the concept…</span>}
        </h1>
        <p className="mt-3 max-w-3xl text-dim">“{project.brief.idea}”</p>
        {project.notices.map((n) => (
          <p key={n} className="mt-3 max-w-3xl rounded-xl border border-warn/30 bg-warn/5 px-4 py-2.5 text-sm text-warn">{n}</p>
        ))}
      </div>

      <nav className="sticky top-0 z-10 -mx-2 mt-8 flex gap-1 overflow-x-auto bg-base/80 px-2 py-3 backdrop-blur-md [scrollbar-width:none]" aria-label="Project sections">
        {TABS.map((t) => (
          <button
            key={t} disabled={!ready[t]} onClick={() => setTab(t)} aria-current={tab === t}
            className={`shrink-0 rounded-full px-4 py-2 text-sm transition ${tab === t ? 'bg-raised text-ink' : 'text-dim hover:text-ink'}`}
          >
            {t}
            {t === 'Experience' && ready.Experience && tab !== t && <i className="ml-2 inline-block size-1.5 rounded-full bg-accent align-middle" />}
          </button>
        ))}
      </nav>

      <div className="mt-8">
        {tab === 'Pipeline' && <Pipeline project={project} onUpdate={update} onTab={(t) => setTab(t as Tab)} />}
        {tab === 'Direction' && <DirectionView project={project} />}
        {tab === 'Assets' && <AssetStudio project={project} onUpdate={update} />}
        {tab === 'Experience' && <ExperienceView project={project} config={config} onUpdate={update} onOpen={onOpen} />}
      </div>
    </main>
  )
}
