import { label, type Ticket } from '../types'
import { PriorityBadge, StatusBadge } from './Badges'

const ago = (iso: string) => {
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000)
  if (m < 1) return 'just now'
  if (m < 60) return `${m}m ago`
  if (m < 1440) return `${Math.round(m / 60)}h ago`
  return new Date(iso).toLocaleDateString()
}

export function TicketTable({ items, selected, onSelect }: { items: Ticket[]; selected?: string; onSelect: (t: Ticket) => void }) {
  return (
    <div className="table-wrap">
      <table className="tickets">
        <thead>
          <tr><th>Subject</th><th>Customer</th><th>Category</th><th>Priority</th><th>Status</th><th>Assignee</th><th>Created</th></tr>
        </thead>
        <tbody>
          {items.map((t) => (
            <tr key={t.id} className={t.id === selected ? 'selected' : ''} onClick={() => onSelect(t)}
              tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && onSelect(t)}>
              <td data-label="Subject" className="subject">{t.subject}{t.manual_override && <span className="tag-mini" title="Category/priority set manually">manual</span>}</td>
              <td data-label="Customer">{t.customer_name}<div className="muted">{t.customer_email}</div></td>
              <td data-label="Category">{label(t.category)}</td>
              <td data-label="Priority"><PriorityBadge value={t.priority} /></td>
              <td data-label="Status"><StatusBadge value={t.status} /></td>
              <td data-label="Assignee">{t.assigned_to ?? <span className="muted">Unassigned</span>}</td>
              <td data-label="Created" className="muted">{ago(t.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
