import { useState } from 'react'
import { getAgentLogsDashboard } from '../api'
import {
  ActivityBars, AgentLogFeed, AgentStatCards, ConversationBars, EventMix, ToolBars,
} from '../components/AgentLogCharts'
import { AgentBreakdown, Metrics, UsageTrend } from '../components/UsageCharts'
import AgentActivityLogs from '../components/AgentActivityLogs'
import ConversationList from '../components/ConversationList'
import AppLayout from '../components/AppLayout'
import { Loading } from '../components/DeliveryArt'
import useAgentLogStream from '../hooks/useAgentLogStream'
import useActivity from '../hooks/useActivity'
import useSession from '../hooks/useSession'

export default function AgentLogs() {
  const { user, logout } = useSession()
  if (!user) return null
  return <AppLayout user={user} onLogout={logout}><Dashboard /></AppLayout>
}

function Dashboard() {
  const [view, setView] = useState('conversations')
  const feed = view === 'feed'
  const [filters, setFilters] = useState({})
  const [refresh, setRefresh] = useState(0)
  const [status, setStatus] = useState('Paused')
  const live = feed && status !== 'Paused' && status !== 'Offline'
  const { data, error } = useActivity(getAgentLogsDashboard, filters, refresh)

  useAgentLogStream(live, setRefresh, setStatus)
  const { charts, summary } = data || {}
  const hasFilters = Object.values(filters).some(Boolean)
  const filter = key => value => setFilters({ ...filters, [key]: value })

  return (
    <div className="activity">
      <div className="page-head">
        <div>
          <h1 className="display">Agent logs</h1>
          <p className="lede">Follow support conversations, tool calls and recorded token usage.</p>
        </div>
        <div className="toolbar">
          {feed && <button className="btn quiet small" aria-pressed={live}
            onClick={() => setStatus(live ? 'Paused' : 'Connecting')}>
            <span className={`live-dot ${status === 'Live' ? 'on' : 'off'}`} aria-hidden="true" />
            {status}
          </button>}
          <button className="btn quiet small" onClick={() => setRefresh(value => value + 1)}>Refresh</button>
        </div>
      </div>
      <div className="activity-tabs">
        <button aria-pressed={view === 'conversations'} onClick={() => { setView('conversations'); setStatus('Paused'); setFilters({}) }}>Conversations</button>
        <button aria-pressed={feed} onClick={() => { setView('feed'); setStatus('Paused') }}>Activity feed</button>
        <button aria-pressed={view === 'story'} onClick={() => { setView('story'); setStatus('Paused'); setFilters({}) }}>Agent activity logs</button>
        {hasFilters && <button onClick={() => setFilters({})}>Clear filters</button>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {!error && !data && <Loading>Loading agent activity…</Loading>}
      {view === 'story' && <AgentActivityLogs refresh={refresh} />}
      {view === 'conversations' && <>
        {data && <>
          <Metrics items={[
            ['Total tokens', summary.total_api_calls ? summary.total_tokens : null],
            ['Input tokens', summary.total_api_calls ? summary.total_input_tokens : null],
            ['Output tokens', summary.total_api_calls ? summary.total_output_tokens : null],
            ['Recorded API calls', summary.total_api_calls || null],
            ['Tool calls', summary.tool_call_count],
          ]} />
          <div className="usage-grid">
            <UsageTrend days={charts.token_usage} />
            <AgentBreakdown usage={charts.agent_usage} total={summary.total_tokens} />
          </div>
        </>}
        <ConversationList refresh={refresh} />
      </>}
      {feed && data && <>
        <AgentStatCards summary={summary} activeEvent={filters.event_type} onSelectEvent={filter('event_type')} />
        <div className="logs-grid">
          <ActivityBars data={charts.volume} activeDate={filters.date} onSelectDate={filter('date')} />
          <div className="side">
            <EventMix data={charts.events} activeEvent={filters.event_type} onSelectEvent={filter('event_type')} />
          </div>
        </div>
        <div className="logs-grid">
          <div className="main-chart">
            <AgentLogFeed logs={data.recent_logs} filtered={hasFilters} />
          </div>
          <div className="side">
            <ToolBars data={charts.tools} />
            <ConversationBars data={charts.conversations} activeConversation={filters.conversation_id}
              onSelectConversation={filter('conversation_id')} />
          </div>
        </div>
      </>}
    </div>
  )
}
