export type Mode = 'live' | 'mock'

export interface Brief {
  idea: string
  audience: string
  style: string
  output_format: string
  tone: string
  interaction: string
  question_count: number
  difficulty: 'easy' | 'medium' | 'hard'
  format: 'auto' | 'duel' | 'lineup' | 'pricetag'
  aesthetic: string
  experience: string
  angle: string
  voice: string
  answers: { agent: string; question: string; answer: string }[]
}

export interface BriefingQuestion {
  id: string; field: 'aesthetic' | 'format' | 'experience' | 'angle' | 'voice'; agent: string; tool: string; question: string
  options: { label: string; value: string; hint: string }[]
}
export interface Briefing { idea: string; questions: BriefingQuestion[]; mode: Mode }

export interface Reference {
  id: string; title: string; category: string; description: string; takeaway: string
  relevance: string; palette: string[]; tags: string[]; image_url: string | null; source_url: string | null
}
export interface Moodboard { query: string; references: Reference[]; principles: string[]; provider: string; mode: Mode }
export interface PaletteColor { name: string; hex: string; role: string }
export interface Direction {
  concept_name: string; tagline: string; summary: string; art_direction: string; theme: string
  palette: PaletteColor[]
  typography: { display: string; body: string; mono: string; notes: string }
  visual_language: string[]; story_structure: string[]; interaction_concept: string
  experience_format: string; style_prompt: string; decisions: string[]; mode: Mode
}
export interface Fact {
  subject: string; claim: string; value: number | null; display: string; source_url: string
  source_title: string; confidence: 'verified' | 'reported' | 'uncertain'; note: string
}
export interface Research {
  topic: string; queries: string[]; sources: { url: string; title: string }[]; facts: Fact[]
  conflicts: string[]; assumptions: string[]; provider: string; mode: Mode
}
export interface Script {
  title: string; hook: string; question: string; outline: string[]
  scenes: { narration: string; on_screen: string; asset_key: string }[]
  items: { id: string; name: string; display: string }[]; share_caption: string
}
export interface Asset {
  key: string; kind: 'image' | 'video' | 'audio'; role: string; aspect: string; prompt: string
  status: 'pending' | 'running' | 'done' | 'error'; provider: string; model: string; mode: Mode
  url: string | null; params: Record<string, unknown>; attempts: number; error: string | null; seed: number
}
export interface Experience {
  spec: { title: string; question: string; question_count: number; difficulty: string; theme: string; format: string; format_key: string; items: unknown[]; bespoke: boolean; kind: string; summary: string; hook: string }
  index_url: string; preview_url: string; zip_url: string | null; files: number; bytes: number; notes: string[]
}
export interface Review {
  score: number; passed: boolean; checks: string[]; refinements: string[]
  issues: { area: string; severity: 'info' | 'warn' | 'fail'; message: string }[]
}
export interface Publish {
  status: 'not_ready' | 'ready' | 'publishing' | 'draft' | 'posted' | 'error'; mode: Mode; handle: string | null
  caption: string; check: Record<string, unknown> | null; receipt: Record<string, unknown> | null
  url: string | null; error: string | null; guest: boolean; expires_at: string | null
}
export interface Stage {
  key: string; agent: string; tool: string; description: string
  status: 'pending' | 'running' | 'done' | 'error' | 'awaiting_approval'
  mode: Mode | null; detail: string; log: string[]; error: string | null
  started_at: number | null; finished_at: number | null
}
export interface Project {
  id: string; created_at: number; brief: Brief; status: 'queued' | 'running' | 'done' | 'error'
  stages: Stage[]; moodboard: Moodboard | null; direction: Direction | null; research: Research | null
  script: Script | null; assets: Asset[]; experience: Experience | null; review: Review | null
  publish: Publish; remix_of: string | null; notices: string[]; change_request: string
}
export interface Config {
  demo_mode: boolean
  integrations: Record<string, { name: string; mode: Mode; note: string }>
  themes: { key: string; label: string; palette: Record<string, string> }[]
  examples: string[]
}
export interface VoiceReply { session_id: string; reply: string; done: boolean; brief: Brief | null; provider: string; mode: Mode }
export interface DifferAccount {
  available?: boolean; state: 'unavailable' | 'guest' | 'connected' | 'awaiting_approval' | string; handle?: string | null
  retry_after?: number | null; url?: string; code?: string; expires_in?: number; message?: string
}
