import type { Brief, Briefing, Config, DifferAccount, Project, VoiceReply } from './types'

/** A random id kept in this browser. The backend keys this visitor's own Differ connection on it. */
function session(): string {
  let id = localStorage.getItem('vybe-session')
  if (!id) {
    id = crypto.randomUUID()
    localStorage.setItem('vybe-session', id)
  }
  return id
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { 'X-Vybe-Session': session(), ...(init?.body ? { 'Content-Type': 'application/json' } : {}) },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    const detail = body?.detail
    throw new Error(typeof detail === 'string' ? detail : detail?.[0]?.msg ?? `Request failed (${res.status})`)
  }
  return res.json()
}

const post = <T,>(path: string, body?: unknown) =>
  call<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })

export const api = {
  config: () => call<Config>('/config'),
  projects: () => call<{ id: string; title: string; status: string; created_at: number }[]>('/projects'),
  project: (id: string) => call<Project>(`/projects/${id}`),
  briefing: (idea: string) => post<Briefing>('/briefing', { idea }),
  create: (brief: Partial<Brief>) => post<Project>('/projects', brief),
  retry: (id: string) => post<Project>(`/projects/${id}/retry`),
  regenerate: (id: string, key: string) => post<Project>(`/projects/${id}/assets/${key}/regenerate`),
  remix: (id: string, body: { difficulty?: string; theme?: string; question_count?: number; format?: string }) =>
    post<Project>(`/projects/${id}/remix`, body),
  refine: (id: string, instruction: string) => post<Project>(`/projects/${id}/refine`, { instruction }),
  intent: (id: string, message: string) => post<{ intent: 'change' | 'new' | 'template' }>(`/projects/${id}/intent`, { message }),
  publish: (id: string, caption: string, makePublic = false) => post<Project>(`/projects/${id}/publish`, { caption, approved: true, post: makePublic }),
  differ: () => call<DifferAccount>('/differ'),
  differConnect: () => post<DifferAccount>('/differ/connect'),
  differDisconnect: () => post<DifferAccount>('/differ/disconnect'),
  voice: (session_id: string | null, message: string) => post<VoiceReply>('/voice', { session_id, message }),
}
