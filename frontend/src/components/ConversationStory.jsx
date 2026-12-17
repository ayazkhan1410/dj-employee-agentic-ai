import { dateTime } from '../format'

const time = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' })

// Plain-language label for each tool call, keyed by who called it.
const TOOL_STEPS = {
  get_order_details: 'Checked the order',
  check_delivery_status: 'Checked the delivery',
  get_refund_history: "Checked the customer's refund history",
  escalate_to_manager: 'Asked the manager to decide',
  escalate_to_risk: 'Manager asked the risk team to review',
  get_user_refund_risk: "Risk team checked the customer's refund pattern",
}

const after = (content, marker) => (content || '').split(marker).slice(1).join(marker).trim()

// Turns messages + agent logs into one list of turns: a customer message and what the AI did about it.
function buildStory(messages, logs, raw) {
  const events = [
    ...messages.map(m => ({ at: new Date(m.created_at), order: m.role === 'user' ? 0 : 2, message: m })),
    ...logs.map(l => ({ at: new Date(l.created_at), order: 1, log: l })),
  ].sort((a, b) => a.at - b.at || a.order - b.order)

  const turns = []
  for (const { message, log } of events) {
    if (message?.role === 'user') {
      turns.push({ id: message.id, at: message.created_at, steps: [{ tone: 'done', title: 'Customer asked', quote: message.content }], tokens: 0, calls: 0 })
      continue
    }
    const turn = turns[turns.length - 1]
    if (!turn) continue
    if (message) {
      turn.steps.push({ tone: 'done', title: 'Replied to the customer', quote: message.content })
    } else if (log.event_type === 'token_usage') {
      turn.calls += 1
      turn.tokens += log.input_tokens + log.output_tokens
    } else if (log.event_type === 'tool_call') {
      turn.steps.push({ tone: 'done', title: TOOL_STEPS[log.tool_name] || `Used ${log.tool_name.replace(/_/g, ' ')}`, agent: log.agent })
    } else if (log.event_type === 'final' && log.agent === 'manager') {
      const reply = raw ? after(log.content, 'Reply: ') : ''
      const [, decision, reason] = /Decision:\s*(.*?)\s*Reason:\s*([\s\S]*)/.exec(reply) || []
      turn.steps.push({ tone: 'done', title: decision ? `Manager decided: ${decision.toLowerCase()}` : 'Manager decided', agent: 'manager', note: decision ? reason : reply })
    } else if (log.event_type === 'final' && log.agent === 'risk') {
      const level = raw ? /Risk level:\s*(\w+)/i.exec(log.content)?.[1] : undefined
      turn.steps.push({ tone: level?.toUpperCase() === 'HIGH' ? 'warn' : 'done', title: level ? `Risk team rated this ${level.toLowerCase()} risk` : 'Risk team gave a verdict', agent: 'risk' })
    } else if (log.event_type === 'manager' || log.event_type === 'risk' || log.event_type === 'support') {
      const who = log.agent === 'unknown' ? 'An agent' : `The ${log.agent}`
      turn.steps.push({ tone: 'warn', title: `${who} ran into a problem`, agent: log.agent, note: 'It could not finish, so the reply may be missing detail.' })
    }
  }
  return turns
}

export default function ConversationStory({ messages, logs, raw, loaded }) {
  const turns = buildStory(messages, logs, raw)
  if (!turns.length) return <p className="activity-empty">{loaded ? 'No customer messages yet.' : 'Loading…'}</p>
  return (
    <div className="story">
      {turns.map((turn, index) => (
        <section key={turn.id} className="story-turn" aria-label={`Question ${index + 1}`}>
          <header>
            <h3>Question {index + 1}</h3>
            <span>
              {time.format(new Date(turn.at))}
              {turn.calls > 0 && ` · ${turn.calls} AI ${turn.calls === 1 ? 'call' : 'calls'}, ${turn.tokens.toLocaleString()} tokens`}
            </span>
          </header>
          <ol>
            {turn.steps.map((step, i) => (
              <li key={i} className={`story-step ${step.tone}`}>
                <span className="story-mark" aria-hidden="true">{step.tone === 'warn' ? '!' : '✓'}</span>
                <div>
                  <b>{step.title}</b>
                  {step.agent && step.agent !== 'support' && <span className={`agent-tag ${step.agent}`}>{step.agent}</span>}
                  {step.note && <p>{step.note}</p>}
                  {step.quote && <p className="story-quote">{step.quote}</p>}
                </div>
              </li>
            ))}
          </ol>
        </section>
      ))}
    </div>
  )
}
