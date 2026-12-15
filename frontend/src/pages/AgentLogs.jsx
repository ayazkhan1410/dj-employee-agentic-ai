import { useCallback, useEffect, useState } from 'react'
import { getAgentLogsDashboard } from '../api'
import {
  ActivityBars,
  AgentLogFeed,
  AgentStatCards,
  ConversationBars,
  EventMix,
  ToolBars,
} from '../components/AgentLogCharts'
import AppLayout from '../components/AppLayout'
import useSession from '../hooks/useSession'
import { Loading } from '../components/DeliveryArt'

const REFRESH_MS = 12000

export default function AgentLogs() {
  const { user, logout } = useSession()
  const [dashboard, setDashboard] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [eventType, setEventType] = useState(null)
  const [date, setDate] = useState(null)
  const [conversationId, setConversationId] = useState(null)
  const [autoRefresh, setAutoRefresh] = useState(true)

  const loadDashboard = useCallback(() => {
    if (!user) return Promise.resolve()
    setLoading(true)
    return getAgentLogsDashboard({
      event_type: eventType || undefined,
      date: date || undefined,
      conversation_id: conversationId || undefined,
    })
      .then((data) => {
        setDashboard(data)
        setError('')
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [user, eventType, date, conversationId])

  useEffect(() => {
    loadDashboard()
  }, [loadDashboard])

  useEffect(() => {
    if (!user || !autoRefresh) return undefined
    const timer = window.setInterval(loadDashboard, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [user, autoRefresh, loadDashboard])

  if (!user) return null

  const hasFilters = Boolean(eventType || date || conversationId)

  return (
    <AppLayout user={user} onLogout={logout}>
      <div className="page-head">
        <div>
          <h1 className="display">What the support agent did</h1>
          <p className="lede">Every request, step by step: the message, the tools it called, what came back and the reply.</p>
        </div>
        <div className="toolbar">
          <button type="button" className="btn quiet small" aria-pressed={autoRefresh} onClick={() => setAutoRefresh((v) => !v)}>
            <span className={`live-dot ${autoRefresh ? 'on' : 'off'}`} aria-hidden="true" />
            {autoRefresh ? 'Live' : 'Paused'}
          </button>
          <button type="button" className="btn quiet small" onClick={loadDashboard} disabled={loading}>
            Refresh
          </button>
          {hasFilters ? (
            <button
              type="button"
              className="btn quiet small"
              onClick={() => {
                setEventType(null)
                setDate(null)
                setConversationId(null)
              }}
            >
              Clear filters
            </button>
          ) : null}
        </div>
      </div>

      {error ? <p className="error">{error}</p> : null}
      {loading && !dashboard ? <Loading>Loading agent activity…</Loading> : null}

      {dashboard ? (
        <>
          <AgentStatCards summary={dashboard.summary} activeEvent={eventType} onSelectEvent={setEventType} />

          <div className="logs-grid">
            <ActivityBars data={dashboard.charts.volume} activeDate={date} onSelectDate={setDate} />
            <div className="side">
              <EventMix data={dashboard.charts.events} activeEvent={eventType} onSelectEvent={setEventType} />
            </div>
          </div>

          <div className="logs-grid">
            <div className="main-chart">
              <AgentLogFeed logs={dashboard.recent_logs} filtered={hasFilters} />
            </div>
            <div className="side">
              <ToolBars data={dashboard.charts.tools} />
              <ConversationBars
                data={dashboard.charts.conversations}
                activeConversation={conversationId}
                onSelectConversation={setConversationId}
              />
            </div>
          </div>
        </>
      ) : null}
    </AppLayout>
  )
}
