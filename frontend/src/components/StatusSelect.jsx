import { getStatusMeta } from './StatusBadge'

const OPTIONS = ['pending', 'processing', 'shipped', 'delivered', 'cancelled']

export default function StatusSelect({ value, onChange, disabled = false, label = 'Order status' }) {
  return (
    <select
      className="select compact"
      aria-label={label}
      value={value}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value)}
    >
      {OPTIONS.map((option) => (
        <option key={option} value={option}>
          {getStatusMeta(option).label}
        </option>
      ))}
    </select>
  )
}
