import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError } from './api'
import { FiltersBar } from './components/FiltersBar'
import { ImportDialog } from './components/ImportDialog'
import { Modal } from './components/Modal'
import { TicketDetail } from './components/TicketDetail'
import { TicketForm } from './components/TicketForm'
import { TicketTable } from './components/TicketTable'
import { Toasts, type Toast } from './components/Toasts'
import { label, type Filters, type Stats, type Ticket, type TicketInput } from './types'

const PAGE = 50
type Dialog = null | { kind: 'create' } | { kind: 'edit'; ticket: Ticket } | { kind: 'import' }

export default function App() {
  const [filters, setFilters] = useState<Filters>({ category: '', priority: '', status: '', q: '', sort: 'created_at' })
  const [items, setItems] = useState<Ticket[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [stats, setStats] = useState<Stats | null>(null)
  const [selected, setSelected] = useState<Ticket | null>(null)
  const [dialog, setDialog] = useState<Dialog>(null)
  const [toasts, setToasts] = useState<Toast[]>([])
  const nextId = useRef(1)

  const toast = useCallback((kind: Toast['kind'], text: string, details?: string[]) => {
    const id = nextId.current++
    setToasts((t) => [...t, { id, kind, text, details }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === 'error' ? 8000 : 4000)
  }, [])

  const fail = useCallback((e: unknown, what: string) => {
    if (e instanceof ApiError) toast('error', `${what}: ${e.message}`, e.details.map((d) => `${d.field}: ${d.message}`))
    else toast('error', `${what}: unexpected error`)
  }, [toast])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [list, s] = await Promise.all([api.list(filters, PAGE, page * PAGE), api.stats()])
      setItems(list.items)
      setTotal(list.total)
      setStats(s)
      setLoadError('')
    } catch (e) {
      setLoadError(e instanceof ApiError ? e.message : 'Failed to load tickets')
    } finally {
      setLoading(false)
    }
  }, [filters, page])

  // Debounce so typing in search doesn't fire a request per keystroke.
  useEffect(() => {
    const t = setTimeout(load, filters.q ? 250 : 0)
    return () => clearTimeout(t)
  }, [load, filters.q])

  const changeFilters = (f: Filters) => { setFilters(f); setPage(0) }

  async function save(data: TicketInput, autoClassify: boolean) {
    try {
      if (dialog?.kind === 'edit') {
        const t = await api.update(dialog.ticket.id, data)
        setSelected(t)
        toast('success', 'Ticket updated')
      } else {
        const t = await api.create(data, autoClassify)
        setSelected(t)
        toast('success', autoClassify ? `Ticket created · classified as ${label(t.category)} / ${t.priority}` : 'Ticket created')
      }
      setDialog(null)
      load()
    } catch (e) {
      fail(e, 'Could not save ticket')
      throw e
    }
  }

  async function remove(t: Ticket) {
    if (!confirm(`Delete ticket “${t.subject}”? This cannot be undone.`)) return
    try {
      await api.remove(t.id)
      setSelected(null)
      toast('success', 'Ticket deleted')
      load()
    } catch (e) { fail(e, 'Could not delete ticket') }
  }

  async function classify(t: Ticket, force: boolean) {
    try {
      const r = await api.classify(t.id, force)
      setSelected(r.ticket)
      toast('success', r.applied
        ? `Classified as ${label(r.category)} / ${r.priority} (${Math.round(r.confidence * 100)}% confidence)`
        : `Suggested ${label(r.category)} / ${r.priority}, manual override kept`)
      load()
      return r
    } catch (e) { fail(e, 'Classification failed') }
  }

  async function doImport(file: File, auto: boolean) {
    try {
      const s = await api.import(file, auto)
      toast(s.failed ? 'error' : 'success', `Imported ${s.successful} of ${s.total} tickets${s.failed ? `, ${s.failed} failed` : ''}`)
      load()
      return s
    } catch (e) { fail(e, 'Import failed') }
  }

  const pages = Math.max(1, Math.ceil(total / PAGE))
  return (
    <div className={`app ${selected ? 'with-detail' : ''}`}>
      <header className="topbar">
        <h1>Support Desk</h1>
        <div className="top-actions">
          <button onClick={() => setDialog({ kind: 'import' })}>Import</button>
          <button className="primary" onClick={() => setDialog({ kind: 'create' })}>+ New ticket</button>
        </div>
      </header>

      {stats && (
        <div className="stats">
          <div><b>{stats.total}</b><span>Total</span></div>
          <div><b>{stats.open}</b><span>Open</span></div>
          <div><b>{stats.unassigned}</b><span>Unassigned</span></div>
          <div className="urgent"><b>{stats.by_priority.urgent}</b><span>Urgent</span></div>
          <div><b>{stats.avg_confidence != null ? `${Math.round(stats.avg_confidence * 100)}%` : '—'}</b><span>Avg confidence</span></div>
        </div>
      )}

      <main>
        <section className="list">
          <FiltersBar value={filters} onChange={changeFilters} />
          {loadError ? (
            <div className="empty error"><p>{loadError}</p><button onClick={load}>Retry</button></div>
          ) : !loading && items.length === 0 ? (
            <div className="empty">
              <p>{total === 0 && !filters.category && !filters.priority && !filters.status && !filters.q
                ? 'No tickets yet. Create one or import a file.' : 'No tickets match these filters.'}</p>
            </div>
          ) : (
            <>
              <TicketTable items={items} selected={selected?.id} onSelect={setSelected} />
              <div className="pager">
                <span className="muted">{loading ? 'Loading…' : `${total} ticket${total === 1 ? '' : 's'}`}</span>
                {pages > 1 && <>
                  <button disabled={page === 0} onClick={() => setPage(page - 1)}>‹ Prev</button>
                  <span>{page + 1} / {pages}</span>
                  <button disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>Next ›</button>
                </>}
              </div>
            </>
          )}
        </section>
        {selected && (
          <TicketDetail ticket={selected} onClose={() => setSelected(null)}
            onEdit={() => setDialog({ kind: 'edit', ticket: selected })}
            onDelete={() => remove(selected)} onClassify={(force) => classify(selected, force)} />
        )}
      </main>

      {dialog?.kind === 'create' && <Modal title="New ticket" onClose={() => setDialog(null)}><TicketForm onSubmit={save} onCancel={() => setDialog(null)} /></Modal>}
      {dialog?.kind === 'edit' && <Modal title="Edit ticket" onClose={() => setDialog(null)}><TicketForm ticket={dialog.ticket} onSubmit={save} onCancel={() => setDialog(null)} /></Modal>}
      {dialog?.kind === 'import' && <Modal title="Import tickets" onClose={() => setDialog(null)}><ImportDialog onImport={doImport} onClose={() => setDialog(null)} /></Modal>}
      <Toasts items={toasts} dismiss={(id) => setToasts((t) => t.filter((x) => x.id !== id))} />
    </div>
  )
}
