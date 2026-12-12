import { useEffect, useState } from 'react'
import { api } from './api'
import Chat from './components/Chat'
import Landing from './components/Landing'
import Workspace from './components/Workspace'
import type { Config } from './types'

type Route = { page: 'home' } | { page: 'build' } | { page: 'project'; id: string }

const readRoute = (): Route => {
  const hash = window.location.hash
  const id = hash.match(/^#\/p\/([\w-]+)/)?.[1]
  return id ? { page: 'project', id } : hash.startsWith('#/build') ? { page: 'build' } : { page: 'home' }
}

export default function App() {
  const [config, setConfig] = useState<Config | null>(null)
  const [error, setError] = useState('')
  const [route, setRoute] = useState(readRoute)

  useEffect(() => {
    const local = ['localhost', '127.0.0.1'].includes(window.location.hostname)
    api.config().then(setConfig).catch(() => setError(local
      ? 'The VYBE API is not reachable on port 8000. Start the backend, then reload.'
      : 'The builder’s agents run on a VYBE backend, and this hosted copy is not connected to one. The demos on the home page work here; to build your own, run VYBE locally with ./dev.sh.'))
    const onHash = () => setRoute(readRoute())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const go = (path: string) => {
    window.location.hash = path
    setRoute(readRoute())
    window.scrollTo(0, 0)
  }
  const open = (id: string | null) => go(id ? `/p/${id}` : '/build')
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })

  return (
    <div className="mx-auto flex min-h-full max-w-[1240px] flex-col px-6 sm:px-10">
      <header className="flex h-20 items-center justify-between gap-4">
        <button onClick={() => go('/')} className="font-serif text-3xl tracking-tight" aria-label="VYBE home">
          VYBE<span className="text-accent">.</span>
        </button>
        <div className="flex items-center gap-2 sm:gap-5">
          {config?.demo_mode && <span className="label text-warn">Demo mode</span>}
          {route.page === 'home' && (
            <>
              <button className="hidden text-sm text-dim hover:text-ink sm:block" onClick={() => jump('demos')}>Demos</button>
              <button className="hidden text-sm text-dim hover:text-ink sm:block" onClick={() => jump('how')}>How it works</button>
              <button className="btn btn-primary h-9 px-4 text-[13px]" onClick={() => go('/build')}>Start building</button>
            </>
          )}
          {route.page === 'project' && <button className="btn h-9 px-4 text-[13px]" onClick={() => go('/build')}>Back to the builder</button>}
        </div>
      </header>
      {route.page === 'home' ? (
        <Landing onBuild={() => go('/build')} />
      ) : (
        <>
          {error && (
            <div className="card mx-auto mt-16 max-w-xl p-8">
              <p className="label label-dot">Builder offline</p>
              <p className="mt-4 text-dim">{error}</p>
              <button className="btn mt-6" onClick={() => go('/')}>Back to the demos</button>
            </div>
          )}
          {config && (route.page === 'project'
            ? <Workspace key={route.id} id={route.id} config={config} onOpen={open} />
            : <Chat config={config} onOpen={open} />)}
        </>
      )}
    </div>
  )
}
