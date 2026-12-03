// Mirrors the backend Pydantic rules so users get feedback before submitting.
export interface FormValues {
  customer_id: string
  customer_email: string
  customer_name: string
  subject: string
  description: string
  tags: string
  assigned_to: string
  browser: string
}

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/

export function validate(v: FormValues): Record<string, string> {
  const e: Record<string, string> = {}
  const len = (s: string) => s.trim().length
  if (!len(v.customer_id)) e.customer_id = 'Customer ID is required'
  else if (len(v.customer_id) > 100) e.customer_id = 'At most 100 characters'
  if (!EMAIL.test(v.customer_email.trim())) e.customer_email = 'Enter a valid email address'
  if (!len(v.customer_name)) e.customer_name = 'Customer name is required'
  else if (len(v.customer_name) > 200) e.customer_name = 'At most 200 characters'
  if (!len(v.subject)) e.subject = 'Subject is required'
  else if (len(v.subject) > 200) e.subject = 'At most 200 characters'
  if (len(v.description) < 10) e.description = 'At least 10 characters'
  else if (len(v.description) > 2000) e.description = 'At most 2000 characters'
  if (len(v.assigned_to) > 100) e.assigned_to = 'At most 100 characters'
  const tags = parseTags(v.tags)
  if (tags.length > 20) e.tags = 'At most 20 tags'
  else if (tags.some((t) => t.length > 50)) e.tags = 'Each tag must be 50 characters or fewer'
  return e
}

export const parseTags = (s: string) => [...new Set(s.split(/[;,]/).map((t) => t.trim().toLowerCase()).filter(Boolean))]
