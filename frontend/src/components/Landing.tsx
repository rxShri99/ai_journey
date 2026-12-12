import { useEffect, useRef, useState } from 'react'

const DEMOS = [
  {
    id: 'descent-log', title: 'Descent Log 11', family: 'Timeline with a narrator',
    brief: 'How the Apollo 11 moon landing happened',
    what: 'Artie Vance, an invented retired flight controller, tells it in ten dated moments from launch to splashdown. Each moment asks for a different gesture before the story moves on.',
    facts: [['Research', 'Ten events with sources, via Firecrawl'], ['Narrator', 'Invented by the Creative Director, drawn by fal'], ['Built', 'Written from scratch for this brief']],
    tryIt: 'Pull the lever to begin.',
  },
  {
    id: 'hydra-lullaby', title: 'Hydra Lullaby', family: 'Calm piece, no score',
    brief: 'The twelve labours of Hercules, for toddlers',
    what: 'The creator chose felt cut-outs, a lullaby and a gentle grandparent’s voice. There is no timer and nothing to win: you put the Hydra’s heads to sleep.',
    facts: [['Look', 'Aegean felt cut-outs'], ['Research', 'None needed; it states no facts'], ['Built', 'Written from scratch for this brief']],
    tryIt: 'Swipe across the heads.',
  },
  {
    id: 'abyssal-ledger', title: 'Abyssal Ledger', family: 'Guess the real figure',
    brief: 'An interactive documentary about the deepest shipwrecks ever found',
    what: 'Fifteen wrecks and the depth each one lies at. The words on every button and the four result ranks were written in a weary salvager’s voice.',
    facts: [['Research', 'Depths scraped and traced to source by Firecrawl'], ['Look', 'Bioluminescent ghost ship'], ['Built', 'VYBE’s card format, restyled for this brief']],
    tryIt: 'Tap “Dive”, then pick the true depth.',
  },
  {
    id: 'startup-graveyard', title: 'Startup Graveyard', family: 'Head to head',
    brief: 'A premium interactive documentary about the world’s most expensive failed startups',
    what: 'Two headstones, one question: which dead startup raised more? Sixteen companies, each figure read from its cited source, with a streak to keep.',
    facts: [['Research', 'Sixteen funding figures, each with its source'], ['Look', 'Noir editorial'], ['Built', 'VYBE’s card format']],
    tryIt: 'Tap “Enter”, then pick a headstone.',
  },
]

const AGENTS = [
  ['Brief', 'Four agents each ask you one question about your idea. Answer, or let them decide.', 'Chat'],
  ['Visual Researcher', 'Finds design references for the look you chose and extracts their principles.', 'VASA · Pano MCP'],
  ['Creative Director', 'Decides the concept, palette, typeface and what kind of piece it is.', 'fal'],
  ['Researcher', 'Brings back facts with their sources, and leaves out what it cannot trace.', 'Firecrawl'],
  ['Scriptwriter', 'Writes the opening line, the share caption and the promo, in the voice you picked.', 'fal'],
  ['Media Producer', 'Generates the photographs, a narrator portrait when there is one, and cuts the promo video.', 'fal · ffmpeg'],
  ['Experience Designer', 'Writes the piece itself, from scratch, for this concept.', 'fal · Differ bundle'],
  ['Quality Reviewer', 'Runs it in a browser, checks its sources, and sends failures back for repair.', 'Headless Chrome'],
  ['Publisher', 'Uploads a private draft, and only after you approve it.', 'Differ'],
]

const KINDS = [
  ['Timeline', 'A true story told in order by a narrator character. You do one small thing at each moment to move it on.'],
  ['Toy', 'Something to poke, drag or light. No score, no ending.'],
  ['Story', 'Choices that branch, with more than one way out.'],
  ['Maker', 'You make something of your own and send it.'],
  ['About you', 'Answer a few things, get a result worth showing someone.'],
  ['Game or quiz', 'When the idea really is a contest.'],
]

const PHONE_W = 414, PHONE_H = 717

function Head({ label, title, sub }: { label: string; title: string; sub?: string }) {
  return (
    <div className="mb-10 max-w-3xl">
      <p className="label label-dot">{label}</p>
      <h2 className="mt-4 font-serif text-[clamp(38px,5.4vw,68px)] leading-[.96] tracking-tight">{title}</h2>
      {sub && <p className="mt-4 max-w-xl text-dim">{sub}</p>}
    </div>
  )
}

export default function Landing({ onBuild }: { onBuild: () => void }) {
  const [index, setIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [run, setRun] = useState(0)
  const [scale, setScale] = useState(1)
  const slot = useRef<HTMLDivElement>(null)
  const tabs = useRef<(HTMLButtonElement | null)[]>([])
  const demo = DEMOS[index]

  useEffect(() => {
    const el = slot.current
    if (!el) return
    const fit = () => setScale(Math.min(1, el.clientWidth / PHONE_W))
    fit()
    const observer = new ResizeObserver(fit)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const pick = (i: number, focus = false) => {
    setIndex(i)
    setPlaying(false)
    if (focus) tabs.current[i]?.focus()
  }

  return (
    <main className="flex-1 pb-24">
      <section className="grid gap-12 pt-[6vh] lg:grid-cols-[1.25fr_1fr] lg:items-end lg:gap-16">
        <div>
          <p className="label label-dot">AI creative studio</p>
          <h1 className="mt-6 font-serif text-[clamp(54px,9.4vw,128px)] leading-[.9] tracking-tight">
            Ideas deserve to be <em className="text-sand">experienced.</em>
          </h1>
          <p className="mt-7 max-w-xl text-[clamp(18px,1.6vw,21px)] leading-relaxed text-dim">
            Describe an idea. A team of agents finds its look, researches it, generates the media and builds something people can open, touch and pass on.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <button className="btn btn-primary h-12 px-6 text-[15px]" onClick={onBuild}>Start building</button>
            <button className="btn h-12 px-6 text-[15px]" onClick={() => document.getElementById('demos')?.scrollIntoView({ behavior: 'smooth' })}>See what it made</button>
          </div>
        </div>
        <ol className="border-t border-line">
          {[
            ['You say', '“How the Apollo 11 moon landing happened”', true],
            ['The agents ask', 'What world? What kind of thing? What should we bring back? Who tells it?', false],
            ['You get', 'A timeline told by an invented flight controller, with ten sourced moments and a lever to pull.', false],
          ].map(([label, text, quote]) => (
            <li key={label as string} className="grid gap-2 border-b border-line py-5 sm:grid-cols-[132px_1fr] sm:gap-4">
              <span className="label pt-1.5">{label}</span>
              <p className={quote ? 'font-serif text-[22px] italic leading-tight text-sand' : 'text-dim'}>{text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section id="demos" className="scroll-mt-6 pt-[clamp(64px,10vw,128px)]">
        <Head label="Demos" title="Four pieces, each from one line." sub="Every one below was produced by the pipeline and runs right here. Pick one and use it." />
        <div className="grid gap-8 md:grid-cols-[414px_minmax(0,1fr)] xl:grid-cols-[minmax(240px,300px)_414px_minmax(0,1fr)] xl:gap-12">
          <div className="grid grid-cols-1 gap-2 self-start sm:grid-cols-2 md:col-span-2 md:grid-cols-4 xl:col-span-1 xl:grid-cols-1" role="tablist" aria-label="Demos">
            {DEMOS.map((d, i) => (
              <button
                key={d.id} ref={(el) => { tabs.current[i] = el }} role="tab" aria-selected={i === index} tabIndex={i === index ? 0 : -1}
                onClick={() => pick(i)}
                onKeyDown={(e) => {
                  const step = ({ ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 } as Record<string, number>)[e.key]
                  if (!step) return
                  e.preventDefault()
                  pick((i + step + DEMOS.length) % DEMOS.length, true)
                }}
                className={`flex min-h-[72px] items-center gap-3 rounded-2xl border p-2 text-left transition-colors ${
                  i === index ? 'border-accent bg-accent/10 text-ink' : 'border-line text-dim hover:border-faint hover:text-ink'
                }`}
              >
                <img src={`/img/${d.id}.jpg`} alt="" width={56} height={56} loading="lazy" className="size-14 shrink-0 rounded-[10px] object-cover" />
                <span className="grid min-w-0 gap-1">
                  <span className="font-serif text-xl leading-none">{d.title}</span>
                  <span className="font-mono text-[11px] leading-snug text-faint">{d.family}</span>
                </span>
              </button>
            ))}
          </div>

          <div ref={slot} className="grid min-w-0 justify-items-center gap-3 self-start">
            <div style={{ width: Math.floor(PHONE_W * scale), height: Math.floor(PHONE_H * scale) }} className="drop-shadow-[0_40px_60px_rgb(196_120_74/.2)]">
              <div
                className="origin-top-left rounded-[46px] border border-line bg-black p-3"
                style={{ width: PHONE_W, height: PHONE_H, transform: `scale(${scale})` }}
              >
                <div className="relative size-full overflow-hidden rounded-[34px] bg-base">
                  {playing ? (
                    <iframe
                      key={`${demo.id}-${run}`} src={`/demos/${demo.id}/index.html`} title={`${demo.title} (interactive demo)`}
                      allow="autoplay; web-share; clipboard-write" className="absolute inset-0 size-full border-0"
                    />
                  ) : (
                    <button
                      onClick={() => setPlaying(true)}
                      className="absolute inset-0 flex flex-col justify-end gap-4 bg-cover bg-top p-7 text-left"
                      style={{ backgroundImage: `linear-gradient(to top, rgb(10 10 10 / .92), rgb(10 10 10 / .2) 60%), url("/demos/${demo.id}/assets/bg.jpg")` }}
                    >
                      <span className="font-serif text-[54px] leading-[.9] tracking-tight">{demo.title}</span>
                      <span className="self-start rounded-full bg-ink px-5 py-3.5 font-mono text-sm uppercase tracking-[.14em] text-[#0a0a0a]">Tap to start</span>
                    </button>
                  )}
                </div>
              </div>
            </div>
            <div className="flex gap-6 text-sm text-dim">
              <button className="underline decoration-line underline-offset-4 hover:text-ink hover:decoration-accent" onClick={() => { setPlaying(true); setRun((n) => n + 1) }}>Restart</button>
              <a className="underline decoration-line underline-offset-4 hover:text-ink hover:decoration-accent" href={`/demos/${demo.id}/index.html`} target="_blank" rel="noreferrer">Open full screen</a>
            </div>
          </div>

          <article className="min-w-0 self-start" aria-live="polite">
            <p className="label">{demo.family}</p>
            <h3 className="mt-3 font-serif text-[clamp(34px,4vw,46px)] leading-none">{demo.title}</h3>
            <p className="mt-4 font-serif text-[22px] italic leading-tight text-sand">“{demo.brief}”</p>
            <p className="mt-4 text-dim">{demo.what}</p>
            <dl className="mt-6 border-t border-line">
              {demo.facts.map(([k, v]) => (
                <div key={k} className="grid grid-cols-[96px_1fr] gap-4 border-b border-line py-3 text-[15px]">
                  <dt className="label pt-1">{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-5 font-medium"><span className="text-accent">→</span> {demo.tryIt}</p>
            <button className="btn mt-6" onClick={onBuild}>Make your own</button>
          </article>
        </div>
      </section>

      <section id="how" className="scroll-mt-6 pt-[clamp(64px,10vw,128px)]">
        <Head label="How it works" title="Nine agents, each with one job." sub="They pass structured briefs to each other, not chat. You see every stage, which tool it used, and whether it ran live." />
        <ol className="grid gap-px overflow-hidden rounded-[20px] border border-line bg-line sm:grid-cols-2 lg:grid-cols-3">
          {AGENTS.map(([name, text, tool], i) => (
            <li key={name} className="grid content-start gap-2.5 bg-base p-6">
              <span className="font-mono text-xs text-accent">{String(i + 1).padStart(2, '0')}</span>
              <h3 className="font-serif text-[26px] leading-none">{name}</h3>
              <p className="text-[15px] text-dim">{text}</p>
              <span className="mt-1 justify-self-start rounded-full border border-line px-2.5 py-1 font-mono text-[11px] text-dim">{tool}</span>
            </li>
          ))}
        </ol>
      </section>

      <section className="pt-[clamp(64px,10vw,128px)]">
        <Head label="Not only quizzes" title="The piece fits the idea." />
        <ul className="grid gap-x-12 border-t border-line lg:grid-cols-2">
          {KINDS.map(([name, text]) => (
            <li key={name} className="grid gap-2 border-b border-line py-5 sm:grid-cols-[minmax(120px,180px)_1fr] sm:items-baseline sm:gap-4">
              <h3 className="font-serif text-[26px] leading-none">{name}</h3>
              <p className="text-dim">{text}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="mt-[clamp(64px,10vw,128px)] rounded-[28px] border border-line bg-panel/60 px-6 py-14 text-center sm:py-20">
        <p className="label label-dot">Your turn</p>
        <h2 className="mx-auto mt-5 max-w-2xl font-serif text-[clamp(40px,6vw,76px)] leading-[.94] tracking-tight">What’s your next big idea?</h2>
        <p className="mx-auto mt-4 max-w-md text-dim">One line is enough. The agents will ask for the rest.</p>
        <button className="btn btn-primary mt-8 h-12 px-7 text-[15px]" onClick={onBuild}>Start building</button>
      </section>
    </main>
  )
}
