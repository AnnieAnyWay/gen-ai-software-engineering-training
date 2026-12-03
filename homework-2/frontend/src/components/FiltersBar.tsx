import { CATEGORIES, PRIORITIES, STATUSES, label, type Filters } from '../types'

export function FiltersBar({ value, onChange }: { value: Filters; onChange: (f: Filters) => void }) {
  const set = <K extends keyof Filters>(k: K, v: Filters[K]) => onChange({ ...value, [k]: v })
  const active = value.category || value.priority || value.status || value.q
  return (
    <div className="filters">
      <input type="search" placeholder="Search subject, description, customer…" value={value.q}
        onChange={(e) => set('q', e.target.value)} aria-label="Search" />
      <select value={value.category} onChange={(e) => set('category', e.target.value as Filters['category'])} aria-label="Category">
        <option value="">All categories</option>
        {CATEGORIES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
      </select>
      <select value={value.priority} onChange={(e) => set('priority', e.target.value as Filters['priority'])} aria-label="Priority">
        <option value="">All priorities</option>
        {PRIORITIES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
      </select>
      <select value={value.status} onChange={(e) => set('status', e.target.value as Filters['status'])} aria-label="Status">
        <option value="">All statuses</option>
        {STATUSES.map((c) => <option key={c} value={c}>{label(c)}</option>)}
      </select>
      <select value={value.sort} onChange={(e) => set('sort', e.target.value as Filters['sort'])} aria-label="Sort">
        <option value="created_at">Newest</option>
        <option value="updated_at">Recently updated</option>
        <option value="priority">Most urgent</option>
        <option value="subject">Subject A–Z</option>
      </select>
      {active && <button className="ghost" onClick={() => onChange({ category: '', priority: '', status: '', q: '', sort: value.sort })}>Clear</button>}
    </div>
  )
}
