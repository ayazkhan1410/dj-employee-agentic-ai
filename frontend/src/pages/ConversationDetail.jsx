import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { getConversation } from '../api'
import AppLayout from '../components/AppLayout'
import ScrollMore from '../components/ScrollMore'
import { Loading } from '../components/DeliveryArt'
import { Metrics } from '../components/UsageCharts'
import { dateTime } from '../format'
import useAgentLogStream from '../hooks/useAgentLogStream'
import useInfiniteActivity from '../hooks/useInfiniteActivity'
import useSession from '../hooks/useSession'

const timestamp = new Intl.DateTimeFormat(undefined, {
  month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit',
})

const events = {
  tool_call: 'Tool calls', tool_result: 'Tool results', token_usage: 'Token usage',
  final: 'Agent replies', support: 'Support events', manager: 'Manager events', risk: 'Risk events',
}

const eventIcons = {
  tool_call: <path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18v3h3l6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4 2.6-2.6Z" />,
  tool_result: <><circle cx="12" cy="12" r="9" /><path d="m8 12.5 2.8 2.8L16 9.5" /></>,
  token_usage: <path d="M13 2 4 14h7l-1 8 9-12h-7l1-8Z" />,
  final: <path d="m21 3-9.5 9.5M21 3l-6.5 18-3-8.5L3 9.5 21 3Z" />,
  support: <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z" />,
  manager: <><circle cx="9" cy="8" r="4" /><path d="M2 21c0-4 3-6.5 7-6.5M15 17l2 2 4-4.5" /></>,
  risk: <path d="M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6l-8-3Zm0 6v4m0 3h.01" />,
}

function EventIcon({ type, agent }) {
  return (
    <i className={`event-icon ${agent}`} aria-hidden="true">
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        {eventIcons[type] || eventIcons.support}
      </svg>
    </i>
  )
}

function Timeline({ logs, loaded, raw }) {
  if (!logs.length) return <p className="activity-empty">{loaded ? 'No matching events.' : 'Loading…'}</p>
  return (
    <ol className="activity-timeline">
      {logs.map(log => (
        <li key={log.id}>
          <time dateTime={log.created_at}>{timestamp.format(new Date(log.created_at))}</time>
          <span className={`agent-tag ${log.agent}`}>{log.agent}</span>
          <div>
            <EventIcon type={log.event_type} agent={log.agent} />
            <strong>{log.event_label}</strong>
            {log.tool_name && <code>{log.tool_name}</code>}
            {log.event_type === 'token_usage' && <span> {log.input_tokens.toLocaleString()} input · {log.output_tokens.toLocaleString()} output</span>}
            {raw && <details><summary>View raw log #{log.id}</summary><pre>{log.content}</pre></details>}
          </div>
        </li>
      ))}
    </ol>
  )
}

function TokenTable({ usage }) {
  if (!usage.length) return <p className="activity-empty">No token usage was recorded for this conversation.</p>
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr><th>Agent</th><th>API calls</th><th>Input tokens</th><th>Output tokens</th><th>Total</th></tr></thead>
        <tbody>{usage.map(row => (
          <tr key={row.agent}>
            <td><span className={`agent-tag ${row.agent}`}>{row.agent}</span></td>
            <td>{row.api_calls}</td><td>{row.input_tokens.toLocaleString()}</td>
            <td>{row.output_tokens.toLocaleString()}</td><td><b>{row.total_tokens.toLocaleString()}</b></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  )
}

export default function ConversationDetail() {
  const { user, logout } = useSession()
  const { id } = useParams()
  const { state } = useLocation()
  if (!user) return null
  return (
    <AppLayout user={user} onLogout={logout}>
      <div className="activity">
        <Link className="btn quiet small activity-back" to={{ pathname: '/agent-logs', search: state?.from || '' }}>
          <span aria-hidden="true">←</span> All conversations
        </Link>
        <Conversation key={id} id={id} />
      </div>
    </AppLayout>
  )
}

function Conversation({ id }) {
  const [tab, setTab] = useState('Timeline')
  const [params, setParams] = useState({})
  const [refresh, setRefresh] = useState(0)
  useAgentLogStream(true, setRefresh)
  const messages = tab === 'Messages'
  const tokens = tab === 'Token usage'
  const list = useInfiniteActivity(getConversation, { ...params, id, page_size: 20 }, {
    pageParam: messages ? 'message_page' : 'log_page',
    pick: page => messages
      ? { items: page.messages, total: page.pagination.messages.count }
      : { items: page.agent_logs, total: page.pagination.agent_logs.count },
    refresh,
  })
  const { first: data, error } = list
  function filter(event) {
    setParams({ ...params, [event.target.name]: event.target.value })
  }

  if (error && !data) return <p className="error" role="alert">{error} <button className="btn small" onClick={() => { setParams({}); setRefresh(refresh + 1) }}>Retry</button></p>
  if (!data) return <Loading>Loading conversation…</Loading>
  const { summary } = data
  const tabs = ['Timeline', 'Messages', 'Token usage']
  if (data.can_view_raw) tabs.push('Raw logs')

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="display activity-title" title={data.title}>{data.title}</h1>
          <p className="lede">Conversation #{id}{data.order_id && ` · Order #${data.order_id}`} · {dateTime(data.created_at)}</p>
        </div>
        <div className="activity-actions">
          <button type="button" className="btn quiet small" onClick={() => setRefresh(refresh + 1)}>Refresh</button>
          {data.order_id && <Link className="btn small" to={`/orders/${data.order_id}`}>Open order</Link>}
        </div>
      </div>
      <Metrics items={[
        ['Messages', summary.message_count], ['Events', summary.log_count], ['Tool calls', summary.tool_call_count],
        ['Recorded API calls', summary.api_call_count || null], ['Total tokens', summary.api_call_count ? summary.total_tokens : null],
      ]} />
      <div className="activity-tabs">
        {tabs.map(name => <button key={name} aria-pressed={name === tab} onClick={() => setTab(name)}>{name}</button>)}
      </div>
      <section className="card" aria-label={tab}>
        {tokens ? <TokenTable usage={data.token_usage} /> : <>
          <div className="activity-controls">
            {!messages && <>
              <select aria-label="Agent" name="agent" value={params.agent || ''} onChange={filter}>
                <option value="">All agents</option>
                {['Support', 'Manager', 'Risk'].map(agent => <option key={agent} value={agent.toLowerCase()}>{agent}</option>)}
              </select>
              <select aria-label="Event type" name="event_type" value={params.event_type || ''} onChange={filter}>
                <option value="">All events</option>
                {Object.entries(events).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </>}
            <select aria-label="Sort by" name="ordering" value={params.ordering || 'created_at'} onChange={filter}>
              <option value="created_at">Oldest first</option><option value="-created_at">Newest first</option>
            </select>
          </div>
          {messages ? (
            list.items.length ? list.items.map(message => (
              <article key={message.id} className={`activity-message ${message.role === 'user' ? 'customer' : 'assistant'}`}>
                <span className="message-icon" aria-hidden="true">
                  {message.role === 'user' ? (
                    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                      <circle cx="12" cy="8" r="4" /><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7" />
                    </svg>
                  ) : (
                    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z" /><path d="M9 11h.01M12 11h.01M15 11h.01" />
                    </svg>
                  )}
                </span>
                <div>
                  <strong>{message.role === 'user' ? 'Customer' : 'Assistant'}</strong>
                  <time dateTime={message.created_at}>{dateTime(message.created_at)}</time>
                  <p>{message.content}</p>
                </div>
              </article>
            )) : <p className="activity-empty">{list.ready ? 'No messages yet.' : 'Loading…'}</p>
          ) : <Timeline logs={list.items} loaded={list.ready} raw={tab === 'Raw logs' && data.can_view_raw} />}
          <ScrollMore shown={list.items.length} total={list.total} hasMore={list.hasMore}
            loading={list.loading} error={list.error} onMore={list.loadMore} />
        </>}
      </section>
    </>
  )
}
