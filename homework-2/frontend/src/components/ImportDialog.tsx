import { useState, type DragEvent } from 'react'
import type { ImportSummary } from '../types'

export function ImportDialog({ onImport, onClose }: { onImport: (f: File, auto: boolean) => Promise<ImportSummary | undefined>; onClose: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [auto, setAuto] = useState(true)
  const [busy, setBusy] = useState(false)
  const [summary, setSummary] = useState<ImportSummary | null>(null)
  const [drag, setDrag] = useState(false)
  const [error, setError] = useState('')

  function pick(f: File | undefined) {
    setSummary(null)
    setError('')
    if (!f) return
    if (!/\.(csv|json|xml)$/i.test(f.name)) return setError('Choose a .csv, .json or .xml file.')
    if (f.size > 5 * 1024 * 1024) return setError('File is larger than 5 MB.')
    setFile(f)
  }
  const drop = (e: DragEvent) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]) }

  async function run() {
    if (!file) return
    setBusy(true)
    setSummary((await onImport(file, auto)) ?? null)
    setBusy(false)
  }

  return (
    <div className="import">
      <label className={`dropzone ${drag ? 'drag' : ''}`} onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
        onDragLeave={() => setDrag(false)} onDrop={drop}>
        <input type="file" accept=".csv,.json,.xml" onChange={(e) => pick(e.target.files?.[0])} />
        {file ? <><strong>{file.name}</strong><span className="muted">{(file.size / 1024).toFixed(1)} KB</span></>
          : <><strong>Drop a file here or click to choose</strong><span className="muted">CSV, JSON or XML · max 5 MB</span></>}
      </label>
      {error && <p className="field-error">{error}</p>}
      <label className="check"><input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} /> Auto-classify imported tickets</label>

      {summary && (
        <div className="summary">
          <div className="summary-stats">
            <div><b>{summary.total}</b><span>records</span></div>
            <div className="ok"><b>{summary.successful}</b><span>imported</span></div>
            <div className={summary.failed ? 'bad' : ''}><b>{summary.failed}</b><span>failed</span></div>
          </div>
          {summary.errors.length > 0 && (
            <ul className="import-errors">
              {summary.errors.map((e) => (
                <li key={e.record}><strong>Record {e.record}{e.line ? ` (line ${e.line})` : ''}:</strong>{' '}
                  {e.errors.map((d) => `${d.field}: ${d.message}`).join('; ')}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="form-actions">
        <span className="spacer" />
        <button className="ghost" onClick={onClose}>{summary ? 'Done' : 'Cancel'}</button>
        <button className="primary" disabled={!file || busy} onClick={run}>{busy ? 'Importing…' : 'Import'}</button>
      </div>
    </div>
  )
}
