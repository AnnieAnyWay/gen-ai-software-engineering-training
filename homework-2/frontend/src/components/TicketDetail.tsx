import { useEffect, useState } from 'react'
import { api } from '../api'
import { label, type ClassificationEvent, type ClassifyResponse, type Ticket } from '../types'
import { Confidence, PriorityBadge, StatusBadge } from './Badges'

interface Props {
  ticket: Ticket
  onEdit: () => void
  onDelete: () => void
  onClassify: (force: boolean) => Promise<ClassifyResponse | undefined>
  onClose: () => void
}

const fmt = (iso: string | null) => (iso ? new Date(iso).toLocaleString() : '—')

export function TicketDetail({ ticket, onEdit, onDelete, onClassify, onClose }: Props) {
  const [history, setHistory] = useState<ClassificationEvent[]>([])
  const [last, setLast] = useState<ClassifyResponse | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setLast(null)
    api.history(ticket.id).then(setHistory).catch(() => setHistory([]))
  }, [ticket.id, ticket.updated_at])

  async function classify(force: boolean) {
    setBusy(true)
    const r = await onClassify(force)
    if (r) setLast(r)
    setBusy(false)
  }

  const c = ticket.classification
  return (
    <aside className="detail" aria-label="Ticket details">
      <header>
        <button className="icon close" aria-label="Close details" onClick={onClose}>×</button>
        <div className="badges"><PriorityBadge value={ticket.priority} /><StatusBadge value={ticket.status} />
          <span className="badge cat">{label(ticket.category)}</span>
          {ticket.manual_override && <span className="badge manual">Manual override</span>}</div>
        <h2>{ticket.subject}</h2>
        <p className="muted">{ticket.customer_name} · {ticket.customer_email} · {ticket.customer_id}</p>
      </header>

      <p className="description">{ticket.description}</p>

      <div className="actions">
        <button className="primary" onClick={() => classify(false)} disabled={busy}>{busy ? 'Classifying…' : 'Auto-classify'}</button>
        {ticket.manual_override && <button onClick={() => classify(true)} disabled={busy} title="Replace the manual category/priority">Re-classify (force)</button>}
        <button onClick={onEdit}>Edit</button>
        <button className="danger" onClick={onDelete}>Delete</button>
      </div>

      {last && !last.applied && (
        <p className="notice">Suggestion not applied because an agent set category/priority manually. Use “Re-classify (force)” to replace it.</p>
      )}

      <section>
        <h3>Classification</h3>
        {c ? (
          <dl className="kv">
            <dt>Suggested</dt><dd>{label(c.category)} · <PriorityBadge value={c.priority} /></dd>
            <dt>Confidence</dt><dd><Confidence value={c.confidence} /> <span className="muted">(category {Math.round(c.category_confidence * 100)}%, priority {Math.round(c.priority_confidence * 100)}%)</span></dd>
            <dt>Keywords</dt><dd>{c.keywords_found.length ? c.keywords_found.map((k) => <span key={k} className="chip">{k}</span>) : <span className="muted">none</span>}</dd>
            <dt>Reasoning</dt><dd>{c.reasoning}</dd>
            <dt>Classified</dt><dd>{fmt(c.classified_at)}</dd>
          </dl>
        ) : <p className="muted">Not classified yet. Click “Auto-classify”.</p>}
      </section>

      <section>
        <h3>Details</h3>
        <dl className="kv">
          <dt>Assigned to</dt><dd>{ticket.assigned_to ?? '—'}</dd>
          <dt>Tags</dt><dd>{ticket.tags.length ? ticket.tags.map((t) => <span key={t} className="chip">{t}</span>) : '—'}</dd>
          <dt>Source</dt><dd>{label(ticket.metadata.source)}</dd>
          <dt>Device</dt><dd>{ticket.metadata.device_type ? label(ticket.metadata.device_type) : '—'}</dd>
          <dt>Browser</dt><dd>{ticket.metadata.browser ?? '—'}</dd>
          <dt>Created</dt><dd>{fmt(ticket.created_at)}</dd>
          <dt>Updated</dt><dd>{fmt(ticket.updated_at)}</dd>
          <dt>Resolved</dt><dd>{fmt(ticket.resolved_at)}</dd>
          <dt>ID</dt><dd className="mono">{ticket.id}</dd>
        </dl>
      </section>

      {history.length > 0 && (
        <section>
          <h3>Decision log</h3>
          <ol className="history">
            {[...history].reverse().map((h, i) => (
              <li key={i}>
                <span className="muted">{fmt(h.timestamp)}</span> · <strong>{label(h.trigger)}</strong>: {label(h.category)} / {h.priority}
                {h.confidence != null && <> ({Math.round(h.confidence * 100)}%)</>}
                {!h.applied && <span className="muted"> · not applied</span>}
                {h.note && <div className="muted">{h.note}</div>}
              </li>
            ))}
          </ol>
        </section>
      )}
    </aside>
  )
}
