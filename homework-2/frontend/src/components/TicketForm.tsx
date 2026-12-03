import { useState, type FormEvent } from 'react'
import { ApiError } from '../api'
import { CATEGORIES, DEVICES, PRIORITIES, SOURCES, STATUSES, label, type Category, type Device, type Priority, type Source, type Status, type Ticket, type TicketInput } from '../types'
import { parseTags, validate, type FormValues } from '../validation'

interface Props {
  ticket?: Ticket
  onSubmit: (data: TicketInput, autoClassify: boolean) => Promise<void>
  onCancel: () => void
}

export function TicketForm({ ticket, onSubmit, onCancel }: Props) {
  const [v, setV] = useState<FormValues>({
    customer_id: ticket?.customer_id ?? '',
    customer_email: ticket?.customer_email ?? '',
    customer_name: ticket?.customer_name ?? '',
    subject: ticket?.subject ?? '',
    description: ticket?.description ?? '',
    tags: ticket?.tags.join(', ') ?? '',
    assigned_to: ticket?.assigned_to ?? '',
    browser: ticket?.metadata.browser ?? '',
  })
  const [category, setCategory] = useState<Category | ''>(ticket?.category ?? '')
  const [priority, setPriority] = useState<Priority | ''>(ticket?.priority ?? '')
  const [status, setStatus] = useState<Status>(ticket?.status ?? 'new')
  const [source, setSource] = useState<Source>(ticket?.metadata.source ?? 'web_form')
  const [device, setDevice] = useState<Device | ''>(ticket?.metadata.device_type ?? '')
  const [autoClassify, setAutoClassify] = useState(true)
  const [touched, setTouched] = useState<Record<string, boolean>>({})
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  const errors = { ...validate(v), ...serverErrors }
  const set = (k: keyof FormValues) => (e: { target: { value: string } }) => {
    setV({ ...v, [k]: e.target.value })
    setServerErrors(({ [k]: _, ...rest }) => rest)
  }
  const blur = (k: string) => () => setTouched({ ...touched, [k]: true })
  const err = (k: string) => (touched[k] && errors[k] ? <span className="field-error">{errors[k]}</span> : null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setTouched(Object.fromEntries(Object.keys(v).map((k) => [k, true])))
    if (Object.keys(validate(v)).length) return
    const data: TicketInput = {
      customer_id: v.customer_id.trim(),
      customer_email: v.customer_email.trim(),
      customer_name: v.customer_name.trim(),
      subject: v.subject.trim(),
      description: v.description.trim(),
      status,
      assigned_to: v.assigned_to.trim() || null,
      tags: parseTags(v.tags),
      metadata: { source, browser: v.browser.trim() || null, device_type: device || null },
    }
    if (ticket) {
      // Only send category/priority when changed, so an edit doesn't flag a manual override by accident.
      if (category && category !== ticket.category) data.category = category
      if (priority && priority !== ticket.priority) data.priority = priority
    } else {
      if (category) data.category = category
      if (priority) data.priority = priority
    }
    setSaving(true)
    try {
      await onSubmit(data, autoClassify)
    } catch (ex) {
      if (ex instanceof ApiError && ex.details.length) {
        setServerErrors(Object.fromEntries(ex.details.map((d) => [d.field.split('.').pop()!, d.message])))
      }
    } finally {
      setSaving(false)
    }
  }

  const field = (k: keyof FormValues, text: string, props: Record<string, unknown> = {}) => (
    <label className={touched[k] && errors[k] ? 'invalid' : ''}>
      {text}
      <input value={v[k]} onChange={set(k)} onBlur={blur(k)} {...props} />
      {err(k)}
    </label>
  )

  return (
    <form className="ticket-form" onSubmit={submit} noValidate>
      <fieldset>
        <legend>Customer</legend>
        <div className="grid3">
          {field('customer_id', 'Customer ID *', { maxLength: 100 })}
          {field('customer_name', 'Name *', { maxLength: 200 })}
          {field('customer_email', 'Email *', { type: 'email' })}
        </div>
      </fieldset>
      <fieldset>
        <legend>Issue</legend>
        {field('subject', 'Subject *', { maxLength: 200 })}
        <label className={touched.description && errors.description ? 'invalid' : ''}>
          Description * <span className="muted counter">{v.description.trim().length}/2000</span>
          <textarea rows={5} value={v.description} onChange={set('description')} onBlur={blur('description')} />
          {err('description')}
        </label>
        <div className="grid3">
          <label>Category
            <select value={category} onChange={(e) => setCategory(e.target.value as Category | '')}>
              <option value="">{ticket ? '—' : 'Auto / other'}</option>
              {CATEGORIES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
            </select>
          </label>
          <label>Priority
            <select value={priority} onChange={(e) => setPriority(e.target.value as Priority | '')}>
              <option value="">{ticket ? '—' : 'Auto / medium'}</option>
              {PRIORITIES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
            </select>
          </label>
          <label>Status
            <select value={status} onChange={(e) => setStatus(e.target.value as Status)}>
              {STATUSES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
            </select>
          </label>
        </div>
        <div className="grid2">
          {field('assigned_to', 'Assigned to', { placeholder: 'agent.name' })}
          {field('tags', 'Tags', { placeholder: 'vip, mobile' })}
        </div>
      </fieldset>
      <fieldset>
        <legend>Metadata</legend>
        <div className="grid3">
          <label>Source
            <select value={source} onChange={(e) => setSource(e.target.value as Source)}>
              {SOURCES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
            </select>
          </label>
          <label>Device
            <select value={device} onChange={(e) => setDevice(e.target.value as Device | '')}>
              <option value="">Unknown</option>
              {DEVICES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
            </select>
          </label>
          {field('browser', 'Browser', { maxLength: 200 })}
        </div>
      </fieldset>
      <div className="form-actions">
        {!ticket && (
          <label className="check"><input type="checkbox" checked={autoClassify} onChange={(e) => setAutoClassify(e.target.checked)} />
            Auto-classify on create</label>
        )}
        <span className="spacer" />
        <button type="button" className="ghost" onClick={onCancel}>Cancel</button>
        <button type="submit" className="primary" disabled={saving}>{saving ? 'Saving…' : ticket ? 'Save changes' : 'Create ticket'}</button>
      </div>
    </form>
  )
}
