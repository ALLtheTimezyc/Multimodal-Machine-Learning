import { createContext, useContext } from 'react'

export interface Item {
  id: string
  kind: 'image' | 'paper'
  title: string
  name: string
  path: string
  authors: string
  year: string
  abstract: string
  topic: string
  tags: string[]
  notes: string
  added: string
  collections: string[]
  summary: string
  pages: number
  height: number
  width: number
  favorite: boolean
}
export interface Hit extends Item {
  score: number
  snippet: string
  page: number
}
export interface State {
  items: Item[]
  profile: 'lite' | 'pro'
  llm: boolean
  vision: boolean
  root: string
  undo: boolean
  topics: string[]
  collections: string[]
  device: string
  ai_classify?: boolean
  models: {
    text: string
    image: string
    llm: string
    vlm?: string
    text_backend?: string
    reranker?: string | null
  }
}
export type View = 'home' | 'papers' | 'images' | 'star' | 'organize' | 'graph' | 'chat' | 'settings' | 'search'
export type Scope = 'all' | 'paper' | 'image'
export type Patch = Partial<Pick<Item, 'favorite' | 'topic' | 'tags' | 'collections' | 'notes'>>
export type Dialog =
  | { kind: 'reader'; id: string; page: number; snippet: string }
  | { kind: 'import' }
  | { kind: 'find' }
export interface Workspace {
  state: State
  nav: (view: View) => void
  updateItem: (item: Item) => void
  patch: (id: string, fields: Patch) => Promise<Item | undefined>
  show: (dialog: Dialog | null) => void
  open: (item: Item, page?: number, snippet?: string) => void
  search: (query: string, scope?: Scope) => void
  similar: (file: File) => void
  ask: (ids: string[], question?: string) => void
  organize: (ids: string[]) => void
  toast: (message: string) => void
  refresh: () => Promise<void>
}
export const Context = createContext<Workspace | null>(null)
export const useApp = () => useContext(Context)!
export const thumb = (id: string) => '/api/thumb/' + encodeURIComponent(id)
export const file = (id: string) => '/api/file/' + encodeURIComponent(id)
export const displayPath = (path: string, root: string) =>
  path.startsWith(root + '/')
    ? path.slice(root.length + 1)
    : '…/' + path.replaceAll('\\', '/').split('/').slice(-2).join('/')
// Normalize simple LaTeX variables often embedded in arXiv metadata. Leave other formulas untouched.
const greek: Record<string, string> = {
  alpha: 'α',
  beta: 'β',
  gamma: 'γ',
  delta: 'δ',
  lambda: 'λ',
  mu: 'μ',
  pi: 'π',
  sigma: 'σ',
  tau: 'τ',
  theta: 'θ',
  omega: 'ω',
}
export const normalizeTitle = (s: string) =>
  s.replace(/\$\\([a-z]+)(?:_\{?(\d+)\}?)?\$/g, (whole, letter, index) =>
    greek[letter]
      ? greek[letter] + Array.from(String(index ?? ''), (n) => '₀₁₂₃₄₅₆₇₈₉'[Number(n)]).join('')
      : whole
  )
export const label = (item: Item) => normalizeTitle(item.title || item.name)
export const errorMsg = (error: unknown) => (error instanceof Error ? error.message : String(error))
export async function request(path: string, body?: unknown, method?: string, signal?: AbortSignal) {
  const upload = body instanceof FormData
  const res = await fetch('/api/' + path, {
    method: method ?? (body === undefined ? 'GET' : 'POST'),
    body: upload ? body : JSON.stringify(body),
    headers: upload || !body ? undefined : { 'Content-Type': 'application/json' },
    signal,
  })
  if (!res.ok) {
    const reason = await res.json().catch(() => ({}))
    throw new Error(typeof reason.detail === 'string' ? reason.detail : '请求失败（' + res.status + '）')
  }
  return res
}
export async function api<T>(path: string, body?: unknown, method?: string, signal?: AbortSignal): Promise<T> {
  const res = await request(path, body, method, signal)
  if (!res.headers.get('content-type')?.includes('json'))
    throw new Error('未连接到 Lumen 服务，请检查后端是否已启动。')
  return res.json()
}
export const splitTags = (s: string) => [
  ...new Set(
    s
      .split(/[,，;；\n]/g)
      .map((t) => t.trim())
      .filter(Boolean)
  ),
]
export const sortAdded = (a: Item, b: Item) =>
  String(b.added).localeCompare(String(a.added), 'en', { numeric: true })
export const recent = () => {
  try {
    return JSON.parse(localStorage.getItem('lumen-recent') || '[]') as string[]
  } catch {
    return []
  }
}
export function remember(id: string) {
  try {
    localStorage.setItem('lumen-recent', JSON.stringify([id, ...recent().filter((i) => i !== id)].slice(0, 16)))
  } catch {
    /* optional */
  }
}
export const palette = ['#7964df', '#4e9cbf', '#eb9673', '#54b897', '#9c81d8', '#df79a8', '#d1ae51', '#6582d0']
export const groupCounts = (items: Item[]) => {
  const counts = new Map<string, number>()
  for (const item of items) {
    const t = item.topic || '待分类'
    counts.set(t, (counts.get(t) || 0) + 1)
  }
  return [...counts].sort((a, b) => b[1] - a[1])
}
