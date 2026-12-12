import type { Project, Reference } from '../types'
import { Empty, ModeBadge, Section } from './ui'

function RefCard({ r }: { r: Reference }) {
  const [a, b, c] = [r.palette[0] ?? '#17151d', r.palette[1] ?? '#5b4a80', r.palette[2] ?? '#f1ecf7']
  return (
    <article className="overflow-hidden rounded-2xl border border-line bg-panel">
      {r.image_url ? (
        <img src={r.image_url} alt={r.title} className="aspect-[4/3] w-full object-cover" loading="lazy" />
      ) : (
        <div className="relative aspect-[4/3] overflow-hidden p-5" style={{ background: `linear-gradient(150deg, ${a}, ${b} 140%)` }} aria-hidden="true">
          <p className="font-serif text-4xl leading-[.9]" style={{ color: c }}>{r.title.split(' ').slice(0, 2).join(' ')}</p>
          <span className="absolute bottom-5 left-5 h-px w-16" style={{ background: c }} />
          <span className="absolute bottom-4 right-5 size-10 rounded-full" style={{ background: b, opacity: 0.7 }} />
        </div>
      )}
      <div className="p-5">
        <p className="label">{r.category}</p>
        <h4 className="mt-2 font-serif text-2xl leading-tight">{r.title}</h4>
        <p className="mt-2 text-sm leading-relaxed text-dim">{r.description}</p>
        <p className="mt-3 border-l-2 border-accent pl-3 text-sm leading-relaxed">{r.relevance}</p>
        <div className="mt-4 flex items-center gap-3">
          <span className="flex">
            {r.palette.map((h) => <i key={h} className="-ml-1.5 size-5 rounded-full border border-base first:ml-0" style={{ background: h }} title={h} />)}
          </span>
          <span className="truncate font-mono text-[11px] text-faint">{r.tags.join(' · ')}</span>
        </div>
      </div>
    </article>
  )
}

const CONF = { verified: 'text-ok', reported: 'text-warn', uncertain: 'text-err' } as const

export default function DirectionView({ project }: { project: Project }) {
  const { direction: d, moodboard: m, research: r, script: s } = project
  if (!m) return <Empty>The visual researcher is still looking.</Empty>
  return (
    <div>
      {d && (
        <Section title="Creative concept" aside={<ModeBadge mode={d.mode} />}>
          <div className="grid gap-10 lg:grid-cols-[1.2fr_1fr]">
            <div>
              <p className="font-serif text-[clamp(30px,3.6vw,46px)] leading-[1.02]">{d.summary}</p>
              <p className="mt-6 text-dim"><span className="label mr-3">Interaction</span>{d.interaction_concept}</p>
              <p className="mt-3 text-dim"><span className="label mr-3">Art direction</span>{d.art_direction}</p>
            </div>
            <div>
              <p className="label mb-3">Decisions made</p>
              <ul className="space-y-3 text-sm leading-relaxed">
                {d.decisions.map((x) => <li key={x} className="border-l border-line pl-4">{x}</li>)}
              </ul>
              <p className="label mb-3 mt-7">Visual language</p>
              <ul className="space-y-2 text-sm leading-relaxed text-dim">
                {d.visual_language.map((x) => <li key={x}>— {x}</li>)}
              </ul>
            </div>
          </div>
        </Section>
      )}

      {d && (
        <Section title="Palette and typography">
          <div className="grid gap-10 lg:grid-cols-2">
            <div className="grid grid-cols-3 gap-3">
              {d.palette.map((c) => (
                <div key={c.hex + c.role}>
                  <div className="h-20 rounded-xl border border-white/10" style={{ background: c.hex }} />
                  <p className="mt-2 text-sm">{c.name}</p>
                  <p className="font-mono text-[11px] text-faint">{c.hex} · {c.role}</p>
                </div>
              ))}
            </div>
            <div className="space-y-6">
              <div>
                <p className="label">Display · {d.typography.display}</p>
                <p className="mt-1 font-serif text-6xl leading-none">{d.concept_name}</p>
              </div>
              <div>
                <p className="label">Body · {d.typography.body}</p>
                <p className="mt-1 text-lg">{d.tagline} The quick brown fox jumps over the lazy dog.</p>
              </div>
              <div>
                <p className="label">Figures · {d.typography.mono}</p>
                <p className="mt-1 font-mono text-2xl">$1.75B · 2018 – 2020</p>
              </div>
              <p className="text-sm text-dim">{d.typography.notes}</p>
            </div>
          </div>
        </Section>
      )}

      <Section title="Moodboard" aside={<span className="flex items-center gap-3 font-mono text-[11px] text-faint">{m.provider}<ModeBadge mode={m.mode} /></span>}>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {m.references.map((ref) => <RefCard key={ref.id} r={ref} />)}
        </div>
      </Section>

      {d && s && (
        <Section title="Story and script">
          <div className="grid gap-10 lg:grid-cols-2">
            <ol className="space-y-4">
              {d.story_structure.map((beat, i) => (
                <li key={beat} className="flex gap-4">
                  <span className="font-mono text-xs text-accent">{String(i + 1).padStart(2, '0')}</span>
                  <span className="font-serif text-2xl leading-tight">{beat}</span>
                </li>
              ))}
            </ol>
            <div>
              <p className="label mb-3">Narration and on-screen text</p>
              <ul className="space-y-4">
                {s.scenes.map((sc) => (
                  <li key={sc.on_screen} className="border-l border-line pl-4">
                    <p className="font-serif text-xl">{sc.on_screen}</p>
                    <p className="mt-1 text-sm text-dim">{sc.narration}</p>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Section>
      )}

      {r && (
        <Section title="Research" aside={<span className="flex items-center gap-3 font-mono text-[11px] text-faint">{r.provider}<ModeBadge mode={r.mode} /></span>}>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="label">
                <tr><th className="pb-3 font-normal">Subject</th><th className="pb-3 font-normal">Figure</th><th className="pb-3 font-normal">What it covers</th><th className="pb-3 font-normal">Status</th></tr>
              </thead>
              <tbody>
                {r.facts.map((f) => (
                  <tr key={f.subject} className="border-t border-line align-top">
                    <td className="py-3 pr-4 font-serif text-xl">
                      <a href={f.source_url} target="_blank" rel="noreferrer" className="underline decoration-line underline-offset-4 hover:decoration-accent">{f.subject}</a>
                    </td>
                    <td className="py-3 pr-4 font-mono">{f.display || '—'}</td>
                    <td className="py-3 pr-4 text-dim">{f.claim} {f.note && <span className="text-faint">{f.note}</span>}</td>
                    <td className={`py-3 font-mono text-[11px] uppercase tracking-[.14em] ${CONF[f.confidence]}`}>{f.confidence}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-8 grid gap-8 md:grid-cols-2">
            <div>
              <p className="label mb-3">Conflicts and caveats</p>
              <ul className="space-y-2 text-sm leading-relaxed text-dim">{r.conflicts.map((c) => <li key={c}>— {c}</li>)}</ul>
            </div>
            <div>
              <p className="label mb-3">Assumptions</p>
              <ul className="space-y-2 text-sm leading-relaxed text-dim">{r.assumptions.map((c) => <li key={c}>— {c}</li>)}</ul>
              <p className="mt-4 font-mono text-[11px] text-faint">{r.sources.length} sources, each linked from its row or its card in the game.</p>
            </div>
          </div>
        </Section>
      )}
    </div>
  )
}
