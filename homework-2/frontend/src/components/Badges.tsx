import { label, type Priority, type Status } from '../types'

export const PriorityBadge = ({ value }: { value: Priority }) => <span className={`badge prio-${value}`}>{label(value)}</span>
export const StatusBadge = ({ value }: { value: Status }) => <span className={`badge status-${value}`}>{label(value)}</span>
export const Confidence = ({ value }: { value: number }) => (
  <span className="confidence" title={`Confidence ${Math.round(value * 100)}%`}>
    <span className="bar"><span style={{ width: `${value * 100}%` }} /></span>
    {Math.round(value * 100)}%
  </span>
)
