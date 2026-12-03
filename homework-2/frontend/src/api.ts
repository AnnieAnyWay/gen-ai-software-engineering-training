import type { ClassificationEvent, ClassifyResponse, Filters, ImportSummary, Stats, Ticket, TicketInput, TicketList } from './types'

export const API_URL = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://localhost:8000'

export class ApiError extends Error {
  details: { field: string; message: string }[]
  status: number
  constructor(status: number, message: string, details: { field: string; message: string }[] = []) {
    super(message)
    this.status = status
    this.details = details
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_URL}${path}`, init)
  } catch {
    throw new ApiError(0, `Cannot reach the API at ${API_URL}. Is the backend running?`)
  }
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(res.status, body.error ?? `Request failed (${res.status})`, body.details ?? [])
  return body as T
}

const json = (method: string, data: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
})

export const api = {
  list(f: Filters, limit = 50, offset = 0) {
    const p = new URLSearchParams({ sort: f.sort, order: 'desc', limit: String(limit), offset: String(offset) })
    if (f.category) p.set('category', f.category)
    if (f.priority) p.set('priority', f.priority)
    if (f.status) p.set('status', f.status)
    if (f.q.trim()) p.set('q', f.q.trim())
    return request<TicketList>(`/tickets?${p}`)
  },
  get: (id: string) => request<Ticket>(`/tickets/${id}`),
  create: (data: TicketInput, autoClassify: boolean) =>
    request<Ticket>(`/tickets?auto_classify=${autoClassify}`, json('POST', data)),
  update: (id: string, data: Partial<TicketInput>) => request<Ticket>(`/tickets/${id}`, json('PUT', data)),
  remove: (id: string) => request<void>(`/tickets/${id}`, { method: 'DELETE' }),
  classify: (id: string, force = false) =>
    request<ClassifyResponse>(`/tickets/${id}/auto-classify?force=${force}`, { method: 'POST' }),
  history: (id: string) => request<ClassificationEvent[]>(`/tickets/${id}/classification-history`),
  stats: () => request<Stats>('/stats'),
  import(file: File, autoClassify: boolean) {
    const fd = new FormData()
    fd.append('file', file)
    return request<ImportSummary>(`/tickets/import?auto_classify=${autoClassify}`, { method: 'POST', body: fd })
  },
}
