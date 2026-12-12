import { useState } from 'react'
import { api } from '../api'
import type { Asset, Project } from '../types'
import { Empty, ModeBadge } from './ui'

const SPAN: Record<string, string> = { '16:9': 'sm:col-span-2 aspect-video', '1:1': 'aspect-square', '2:3': 'aspect-[2/3] row-span-2', '9:16': 'aspect-[9/16] row-span-2' }

function Tile({ a, busy, onRegenerate }: { a: Asset; busy: boolean; onRegenerate: () => void }) {
  const [open, setOpen] = useState(false)
  const working = a.status === 'running' || a.status === 'pending'
  return (
    <figure className={`group relative overflow-hidden rounded-2xl border border-line bg-panel ${SPAN[a.aspect] ?? 'aspect-square'}`}>
      {a.url && a.kind === 'image' && <img src={a.url} alt={a.role} className={`size-full object-cover transition ${working ? 'opacity-30 blur-sm' : ''}`} />}
      {a.url && a.kind === 'video' && <video src={a.url} controls playsInline preload="metadata" className={`size-full bg-black object-contain ${working ? 'opacity-30' : ''}`} />}
      {working && (
        <div className="absolute inset-0 grid place-items-center">
          <p className="label flex items-center gap-2 text-accent"><i className="pulse size-2 rounded-full bg-accent" />{String(a.params.queue ?? 'Generating')}</p>
        </div>
      )}
      {a.status === 'error' && !working && (
        <div className="absolute inset-0 grid place-items-center p-6 text-center">
          <p className="text-sm text-err">{a.error}</p>
        </div>
      )}
      <figcaption className={`absolute inset-x-0 ${a.kind === 'video' ? 'top-0 bg-gradient-to-b' : 'bottom-0 bg-gradient-to-t'} from-base/95 to-transparent p-4`}>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-medium">{a.role}</span>
          <ModeBadge mode={a.provider ? a.mode : null} />
          <button className="btn ml-auto h-8 bg-base/60 px-3 text-xs backdrop-blur" disabled={busy || working} onClick={onRegenerate}>Regenerate</button>
        </div>
        <button className="mt-1 text-left font-mono text-[11px] text-dim" onClick={() => setOpen((v) => !v)} aria-expanded={open}>
          {a.provider || 'queued'}{a.model && ` · ${a.model}`} · seed {a.seed} · {open ? 'hide' : 'prompt'}
        </button>
        {open && <p className="mt-2 max-h-28 overflow-y-auto text-xs leading-relaxed text-dim">{a.prompt}</p>}
      </figcaption>
    </figure>
  )
}

export default function AssetStudio({ project, onUpdate }: { project: Project; onUpdate: (p: Project) => void }) {
  const [error, setError] = useState('')
  if (!project.assets.length) return <Empty>No assets yet.</Empty>
  const locked = project.status === 'running' || project.status === 'queued'
  const regenerate = async (key: string) => {
    setError('')
    try {
      onUpdate(await api.regenerate(project.id, key))
    } catch (e) {
      setError((e as Error).message)
    }
  }
  return (
    <div>
      <p className="mb-6 max-w-2xl text-sm text-dim">
        Every asset is generated from the same style prompt and palette. Regenerate any one on its own; the promo video is re-cut from the current stills when you regenerate it.
      </p>
      {error && <p className="mb-4 text-sm text-err">{error}</p>}
      <div className="grid grid-flow-dense grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {project.assets.map((a) => <Tile key={a.key} a={a} busy={locked} onRegenerate={() => regenerate(a.key)} />)}
      </div>
    </div>
  )
}
