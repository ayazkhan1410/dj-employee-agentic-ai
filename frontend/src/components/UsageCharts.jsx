import { useState } from 'react'

const colors = { support: 'var(--label)', manager: 'var(--activity-blue)', risk: 'var(--activity-green)', unknown: 'var(--ink-3)' }
const series = [
  ['input_tokens', 'Input', 'var(--activity-blue)'],
  ['output_tokens', 'Output', 'var(--activity-green)'],
]

export function Metrics({ items }) {
  return (
    <div className="stats activity-stats">
      {items.map(([label, value]) => (
        <div key={label} className="stat">
          <span>{label}</span>
          <strong>{value?.toLocaleString() ?? '—'}</strong>
        </div>
      ))}
    </div>
  )
}

export function UsageTrend({ days }) {
  const [focus, setFocus] = useState(null)
  const peak = Math.max(0, ...days.flatMap(day => [day.input_tokens, day.output_tokens]))
  if (!peak) return (
    <section className="card chart-card">
      <div className="chart-card-head"><h2>Token usage</h2><small>Last 7 days</small></div>
      <p className="activity-empty">No tokens recorded this week. Input and output will appear here after a logged API call.</p>
    </section>
  )
  const active = days[focus]
  const x = i => 10 + i * 100
  const y = value => 116 - (value / peak) * 106

  return (
    <section className="card chart-card">
      <div className="chart-card-head">
        <h2>Token usage</h2>
        <small>{active?.date || 'Last 7 days'}</small>
      </div>
      <div className="usage-key">
        {series.map(([field, label, color]) => (
          <span key={field}><i style={{ background: color }} />{label} <b>{(active ? active[field] : days.reduce((sum, d) => sum + d[field], 0)).toLocaleString()}</b></span>
        ))}
      </div>
      <div className="usage-plot" onMouseLeave={() => setFocus(null)}>
        <svg viewBox="0 0 620 126" preserveAspectRatio="none" aria-hidden="true">
          {[10, 63, 116].map(y => <path key={y} d={`M10 ${y}H610`} stroke="var(--line)" strokeDasharray="4 4" />)}
          {series.map(([field, , color]) => (
            <g key={field} stroke={color} strokeWidth="2.5" fill="var(--surface)">
              <polyline fill="none" points={days.map((day, i) => `${x(i)},${y(day[field])}`).join(' ')} />
              {days.map((day, i) => <circle key={day.date} cx={x(i)} cy={y(day[field])} r={focus === i ? 6 : 3.5} />)}
            </g>
          ))}
        </svg>
        {days.map((day, i) => (
          <button key={day.date} onMouseEnter={() => setFocus(i)} onFocus={() => setFocus(i)}
            onClick={() => setFocus(i)} onBlur={() => setFocus(null)}
            aria-label={`${day.date}, ${day.input_tokens} input, ${day.output_tokens} output`}>
            {new Date(day.date + 'T12:00').toLocaleDateString(undefined, { weekday: 'short' })}
          </button>
        ))}
      </div>
    </section>
  )
}

export function AgentBreakdown({ usage, total }) {
  let end = 0
  const slices = []
  for (const row of usage) {
    const start = end
    end += 100 * row.total_tokens / (total || 1)
    slices.push(`${colors[row.agent]} ${start}% ${end}%`)
  }

  return (
    <section className="card chart-card">
      <div className="chart-card-head"><h2>Tokens by agent</h2><small>All time</small></div>
      <div className="usage-breakdown">
        <div className="usage-ring" aria-hidden="true" style={{ background: total ? `conic-gradient(${slices.join(',')})` : 'var(--line)' }}>
          <strong>{total ? Intl.NumberFormat(undefined, { notation: 'compact' }).format(total) : '—'}</strong>
        </div>
        {usage.length ? (
          <div className="usage-key">
            {usage.map(row => (
              <span key={row.agent}><i style={{ background: colors[row.agent] }} />{row.agent}<b>{row.total_tokens.toLocaleString()}</b></span>
            ))}
          </div>
        ) : <p className="muted">No token usage recorded yet.</p>}
      </div>
    </section>
  )
}
