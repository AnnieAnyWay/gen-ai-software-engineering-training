export interface Toast { id: number; kind: 'success' | 'error'; text: string; details?: string[] }

export function Toasts({ items, dismiss }: { items: Toast[]; dismiss: (id: number) => void }) {
  return (
    <div className="toasts" role="status" aria-live="polite">
      {items.map((t) => (
        <div key={t.id} className={`toast ${t.kind}`}>
          <div>
            <strong>{t.text}</strong>
            {t.details && t.details.length > 0 && (
              <ul>{t.details.slice(0, 5).map((d, i) => <li key={i}>{d}</li>)}</ul>
            )}
          </div>
          <button className="icon" aria-label="Dismiss" onClick={() => dismiss(t.id)}>×</button>
        </div>
      ))}
    </div>
  )
}
