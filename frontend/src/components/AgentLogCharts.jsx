import { Link } from 'react-router-dom'
import { useState } from 'react'
import { dateTime } from '../format'
import { EmptyState } from './DeliveryArt'

const EVENT_COLORS = {
  support: 'var(--ink-2)',
  token_usage: 'var(--activity-green)',
  tool_call: 'var(--label)',
  tool_result: 'var(--st-pending)',
  manager: '#4a7bd9',
  risk: 'var(--st-cancelled)',
  final: 'var(--st-delivered)',
}

function plural(count, word) {
  return `${count} ${word}${count === 1 ? '' : 's'}`
}

export function AgentStatCards({ summary, activeEvent, onSelectEvent }) {
  const cards = [
    { key: null, label: 'All events', value: summary.log_count, note: `${plural(summary.conversation_count ?? 0, 'conversation')}` },
    { key: 'tool_call', label: 'Tool calls', value: summary.tool_call_count, note: 'Lookups the agent chose' },
    { key: 'tool_result', label: 'Tool results', value: summary.tool_result_count, note: 'Data the tools returned' },
    { key: 'final', label: 'Agent replies', value: summary.final_count, note: 'Replies across all agents' },
  ]

  return (
    <div className="stats">
      {cards.map((card) => (
        <button
          key={card.label}
          type="button"
          className="stat"
          aria-pressed={card.key === null ? !activeEvent : activeEvent === card.key}
          onClick={() => onSelectEvent(card.key)}
        >
          <span>{card.label}</span>
          <strong>{card.value}</strong>
          <small>{card.note}</small>
        </button>
      ))}
    </div>
  )
}

export function ActivityBars({ data, activeDate, onSelectDate }) {
  const [hover, setHover] = useState(null)
  const max = Math.max(...data.map((item) => item.value), 1)
  const total = data.reduce((sum, item) => sum + item.value, 0)
  const focus = hover || data.find((item) => item.date === activeDate)

  return (
    <section className="card chart-card main-chart" aria-labelledby="activity-title">
      <div className="chart-card-head">
        <h2 id="activity-title">Activity this week</h2>
        <small className="num">
          {focus ? `${focus.label}: ${plural(focus.value, 'event')}` : `${plural(total, 'event')} in 7 days`}
        </small>
      </div>
      <div className="bars">
        {data.map((item, index) => (
          <button
            key={item.date}
            type="button"
            className="bar"
            aria-pressed={activeDate === item.date}
            aria-label={`${item.label}: ${plural(item.value, 'event')}. Filter the feed to this day`}
            onMouseEnter={() => setHover(item)}
            onMouseLeave={() => setHover(null)}
            onFocus={() => setHover(item)}
            onBlur={() => setHover(null)}
            onClick={() => onSelectDate(activeDate === item.date ? null : item.date)}
          >
            <span style={{ height: `${Math.max((item.value / max) * 100, item.value ? 6 : 1)}%`, '--i': index }} />
          </button>
        ))}
      </div>
      <div className="bar-labels" aria-hidden="true">
        {data.map((item) => (
          <span key={item.date}>{item.label}</span>
        ))}
      </div>
    </section>
  )
}

export function EventMix({ data, activeEvent, onSelectEvent }) {
  const total = data.reduce((sum, item) => sum + item.value, 0)

  return (
    <section className="card chart-card" aria-labelledby="mix-title">
      <div className="chart-card-head">
        <h2 id="mix-title">Event mix</h2>
        <small>Select a type to filter</small>
      </div>
      <div className="mix-bar" aria-hidden="true">
        {total
          ? data.map((item) =>
              item.value ? (
                <span key={item.key} style={{ flexGrow: item.value, background: EVENT_COLORS[item.key] }} />
              ) : null,
            )
          : null}
      </div>
      <ul className="rank">
        {data.map((item) => (
          <li key={item.key}>
            <button
              type="button"
              aria-pressed={activeEvent === item.key}
              onClick={() => onSelectEvent(activeEvent === item.key ? null : item.key)}
            >
              <span className="row">
                <span>
                  <i className="swatch" style={{ background: EVENT_COLORS[item.key] }} />
                  {item.label}
                </span>
                <span className="num">{item.value}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

function RankList({ title, empty, items, isActive, onSelect, describe }) {
  const max = Math.max(...items.map((item) => item.value), 1)
  return (
    <section className="card chart-card" aria-label={title}>
      <div className="chart-card-head">
        <h2>{title}</h2>
      </div>
      {items.length ? (
        <ul className="rank">
          {items.map((item) => {
            const content = (
              <>
                <span className="row">
                  <span>{describe ? describe(item) : item.label}</span>
                  <span className="num">{item.value}</span>
                </span>
                <span className="track">
                  <span style={{ width: `${Math.max((item.value / max) * 100, 4)}%` }} />
                </span>
              </>
            )
            return (
              <li key={item.key}>
                {onSelect ? (
                  <button type="button" aria-pressed={isActive(item)} onClick={() => onSelect(item)}>
                    {content}
                  </button>
                ) : (
                  <div className="rank-item">{content}</div>
                )}
              </li>
            )
          })}
        </ul>
      ) : (
        <p className="muted">{empty}</p>
      )}
    </section>
  )
}

export function ToolBars({ data }) {
  return (
    <RankList
      title="Tools the agent used"
      empty="No tool calls yet. Chat about an order to see them here."
      items={data}
    />
  )
}

export function ConversationBars({ data, activeConversation, onSelectConversation }) {
  return (
    <RankList
      title="Busiest conversations"
      empty="No logged conversations yet."
      items={data}
      describe={(item) => (item.order_id ? `${item.label}, order #${item.order_id}` : item.label)}
      isActive={(item) => String(activeConversation) === String(item.conversation_id)}
      onSelect={(item) =>
        onSelectConversation(
          String(activeConversation) === String(item.conversation_id) ? null : item.conversation_id,
        )
      }
    />
  )
}

export function AgentLogFeed({ logs, filtered }) {
  return (
    <section className="section" aria-labelledby="feed-title">
      <div className="section-head">
        <h2 id="feed-title" className="section-title">
          Step by step
        </h2>
        <span className="muted num">
          {plural(logs.length, filtered ? 'filtered event' : 'event')}
        </span>
      </div>
      {logs.length ? (
        <ol className="card feed">
          {logs.map((log) => (
            <li key={log.id}>
              <time dateTime={log.created_at}>{dateTime(log.created_at)}</time>
              <span className="kind">
                <i className="swatch" style={{ background: EVENT_COLORS[log.event_type] || 'var(--ink-3)' }} />
                {log.event_label}
              </span>
              <div>
                <p>{log.agent} · {log.content}</p>
                <Link className="order-ref" to={`/agent-logs/${log.conversation_id}`}>Conversation #{log.conversation_id} </Link>
                {log.order_id ? <span className="order-ref">Order #{log.order_id}</span> : null}
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <EmptyState art="chat">No agent steps match these filters. Chat with support on an order, then refresh.</EmptyState>
      )}
    </section>
  )
}
