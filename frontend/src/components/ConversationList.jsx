import { useRef } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getConversations } from '../api'
import { dateTime } from '../format'
import useInfiniteActivity from '../hooks/useInfiniteActivity'
import { Loading } from './DeliveryArt'
import ScrollMore from './ScrollMore'

const pickPage = data => ({ items: data.results, total: data.count })

const ORDERINGS = [
  ['-created_at', 'Newest first'], ['created_at', 'Oldest first'], ['-last_message_at', 'Last message'],
  ['-total_tokens', 'Most tokens'], ['total_tokens', 'Fewest tokens'], ['-order_id', 'Order ID ↓'], ['order_id', 'Order ID ↑'],
]

function Stat({ value, label }) {
  return <span className="convo-stat"><b>{value}</b><small>{label}</small></span>
}

export default function ConversationList({ refresh }) {
  const [query, setQuery] = useSearchParams()
  const { page, ...params } = Object.fromEntries(query) // scrolling replaces page links, so ignore old ?page= URLs
  const list = useInfiniteActivity(getConversations, { ...params, page_size: 20 }, { pick: pickPage, refresh })
  const form = useRef(null)
  const timer = useRef()
  const filtered = ['search', 'order_id', 'date_from', 'date_to', 'ordering'].some(key => params[key])

  // Apply filters as the user types or picks, after a short pause.
  function change() {
    clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      const filters = new URLSearchParams(new FormData(form.current))
      for (const key of [...filters.keys()]) if (!filters.get(key)) filters.delete(key)
      setQuery(filters, { replace: true })
    }, 350)
  }

  return (
    <section className="card conversation-list" aria-label="Conversations">
      <form className="convo-filters" ref={form} onChange={change} onSubmit={e => { e.preventDefault(); change() }}>
        <div className="convo-search">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
            <circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" />
          </svg>
          <input className="input" type="search" name="search" placeholder="Search conversations" aria-label="Search conversations"
            maxLength={100} defaultValue={params.search} />
        </div>
        <input className="input compact-input" type="number" name="order_id" min="1" placeholder="Order #" aria-label="Order ID" defaultValue={params.order_id} />
        <div className="convo-dates">
          <input className="input compact-input" type="date" name="date_from" aria-label="From date" defaultValue={params.date_from} />
          <span aria-hidden="true">to</span>
          <input className="input compact-input" type="date" name="date_to" aria-label="To date" defaultValue={params.date_to} />
        </div>
        <select className="select compact" name="ordering" aria-label="Sort by" defaultValue={params.ordering || '-created_at'}>
          {ORDERINGS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
        {filtered && <button type="button" className="text-btn" onClick={() => { form.current.reset(); setQuery({}) }}>Clear</button>}
      </form>

      {list.error && !list.items.length ? <p className="error" role="alert">{list.error}</p> : !list.ready ? <Loading>Loading conversations…</Loading> : !list.total ?
        <p className="activity-empty">No conversations found. Check your filters or start a chat on an order.</p> :
        <>
          <ul className="convo-list">
            {list.items.map(row => (
              <li key={row.conversation_id}>
                <Link className="convo" state={{ from: query.toString() }} to={`/agent-logs/${row.conversation_id}`}>
                  <span className="convo-main">
                    <span className="convo-title">{row.title}</span>
                    <span className="convo-meta">
                      {row.order_id && <span className="convo-order">Order #{row.order_id}</span>}
                      <time dateTime={row.last_message_at}>{dateTime(row.last_message_at || row.created_at)}</time>
                    </span>
                  </span>
                  <span className="convo-stats">
                    <Stat value={row.message_count} label="messages" />
                    <Stat value={row.log_count} label="events" />
                    <Stat value={row.api_call_count ? row.total_tokens.toLocaleString() : '—'} label="tokens" />
                  </span>
                  <span className="convo-go" aria-hidden="true">›</span>
                </Link>
              </li>
            ))}
          </ul>
          <ScrollMore shown={list.items.length} total={list.total} hasMore={list.hasMore}
            loading={list.loading} error={list.error} onMore={list.loadMore} />
        </>}
    </section>
  )
}
