export const CATEGORIES = ['account_access', 'technical_issue', 'billing_question', 'feature_request', 'bug_report', 'other'] as const
export const PRIORITIES = ['urgent', 'high', 'medium', 'low'] as const
export const STATUSES = ['new', 'in_progress', 'waiting_customer', 'resolved', 'closed'] as const
export const SOURCES = ['web_form', 'email', 'api', 'chat', 'phone'] as const
export const DEVICES = ['desktop', 'mobile', 'tablet'] as const

export type Category = (typeof CATEGORIES)[number]
export type Priority = (typeof PRIORITIES)[number]
export type Status = (typeof STATUSES)[number]
export type Source = (typeof SOURCES)[number]
export type Device = (typeof DEVICES)[number]

export interface Metadata { source: Source; browser: string | null; device_type: Device | null }

export interface Classification {
  category: Category
  priority: Priority
  confidence: number
  category_confidence: number
  priority_confidence: number
  reasoning: string
  keywords_found: string[]
  classified_at: string
}

export interface Ticket {
  id: string
  customer_id: string
  customer_email: string
  customer_name: string
  subject: string
  description: string
  category: Category
  priority: Priority
  status: Status
  created_at: string
  updated_at: string
  resolved_at: string | null
  assigned_to: string | null
  tags: string[]
  metadata: Metadata
  classification: Classification | null
  manual_override: boolean
}

export interface TicketInput {
  customer_id: string
  customer_email: string
  customer_name: string
  subject: string
  description: string
  category?: Category | null
  priority?: Priority | null
  status: Status
  assigned_to: string | null
  tags: string[]
  metadata: { source: Source; browser: string | null; device_type: Device | null }
}

export interface TicketList { total: number; limit: number; offset: number; items: Ticket[] }

export interface ClassifyResponse extends Omit<Classification, 'classified_at'> {
  ticket_id: string
  applied: boolean
  ticket: Ticket
}

export interface ClassificationEvent {
  timestamp: string
  trigger: string
  category: Category
  priority: Priority
  confidence: number | null
  keywords_found: string[]
  applied: boolean
  previous_category: Category | null
  previous_priority: Priority | null
  note: string | null
}

export interface ImportSummary {
  format: string
  total: number
  successful: number
  failed: number
  created_ids: string[]
  errors: { record: number; line: number | null; errors: { field: string; message: string }[] }[]
}

export interface Stats {
  total: number
  open: number
  unassigned: number
  by_priority: Record<Priority, number>
  classified: number
  manual_overrides: number
  avg_confidence: number | null
}

export interface Filters {
  category: Category | ''
  priority: Priority | ''
  status: Status | ''
  q: string
  sort: 'created_at' | 'updated_at' | 'priority' | 'subject'
}

export const label = (v: string) => v.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())
