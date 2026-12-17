import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getConversation, getConversations } from '../api'
import { dateTime } from '../format'
import useInfiniteActivity from '../hooks/useInfiniteActivity'
import ConversationStory from './ConversationStory'
import { Loading } from './DeliveryArt'
import ScrollMore from './ScrollMore'

const pickConversations = data => ({ items: data.results, total: data.count })
const pickLogs = page => ({ items: page.agent_logs, total: page.pagination.agent_logs.count })

// One conversation's story. Loads every event page, since the story needs the whole history.
// shortcut: only the first 50 messages are used, upgrade if chats grow past that.
function ConversationActivity({ id }) {
  const list = useInfiniteActivity(getConversation, { id, page_size: 50 }, { pageParam: 'log_page', pick: pickLogs })
  const { first, hasMore, loading, error, loadMore } = list
  useEffect(() => {
    if (hasMore && !loading && !error) loadMore()
  }, [hasMore, loading, error, loadMore])

  if (error && !first) return <p className="error" role="alert">{error}</p>
  if (!first) return <Loading>Loading activity…</Loading>
  return <ConversationStory messages={first.messages} logs={list.items} raw={first.can_view_raw} loaded={list.ready && !hasMore} />
}

// "Agent activity logs" tab: what the AI did for each conversation, one expandable card each.
export default function AgentActivityLogs({ refresh }) {
  const list = useInfiniteActivity(getConversations, { page_size: 10, ordering: '-created_at' }, { pick: pickConversations, refresh })
  const [openId, setOpenId] = useState(null)
  const opened = openId ?? list.items[0]?.conversation_id

  if (list.error && !list.items.length) return <p className="error" role="alert">{list.error}</p>
  if (!list.ready) return <Loading>Loading conversations…</Loading>
  if (!list.total) return <p className="activity-empty">No conversations yet.</p>
  return (
    <section className="agent-activity" aria-label="Agent activity logs">
      {list.items.map(chat => {
        const open = chat.conversation_id === opened
        return (
          <article key={chat.conversation_id} className={`card agent-activity-item${open ? ' open' : ''}`}>
            <button type="button" className="agent-activity-head" aria-expanded={open} onClick={() => setOpenId(open ? 0 : chat.conversation_id)}>
              <span>
                <b>{chat.title}</b>
                <small>
                  {chat.order_id ? `Order #${chat.order_id} · ` : ''}{dateTime(chat.created_at)}
                  {' · '}{chat.log_count} {chat.log_count === 1 ? 'event' : 'events'}
                </small>
              </span>
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
            </button>
            {open && (
              <div className="agent-activity-body">
                <ConversationActivity id={chat.conversation_id} />
                <Link className="btn quiet small" to={`/agent-logs/${chat.conversation_id}`}>Open full conversation</Link>
              </div>
            )}
          </article>
        )
      })}
      <ScrollMore shown={list.items.length} total={list.total} hasMore={list.hasMore}
        loading={list.loading} error={list.error} onMore={list.loadMore} />
    </section>
  )
}
