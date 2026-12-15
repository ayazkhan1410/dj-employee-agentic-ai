import { useEffect, useRef, useState } from 'react'
import { getOrderChatSupport, sendChatSupport, sendOrderChatSupport } from '../api'

function welcomeMessage(orderId) {
  return {
    id: 'welcome',
    from: 'agent',
    text: orderId
      ? `I can help with order #${orderId}: where it is, its status, or a refund.`
      : 'Ask about any of your orders: tracking, status or refunds.',
  }
}

const QUICK_PROMPTS = [
  'Where is my order?',
  'What is my order status?',
  'I want a refund',
  'What is your return and exchange policy?',
]

function mapHistoryMessages(history, orderId) {
  if (!Array.isArray(history) || !history.length) return [welcomeMessage(orderId)]

  return [...history]
    .sort((a, b) => {
      const left = a.created_at || ''
      const right = b.created_at || ''
      if (left === right) return (a.id || 0) - (b.id || 0)
      return left.localeCompare(right)
    })
    .map((item) => ({
      id: item.id ?? `${item.role}-${item.created_at}`,
      from: item.role === 'user' || item.from === 'user' ? 'user' : 'agent',
      text: item.content || item.text || item.message || '',
    }))
    .filter((item) => item.text)
}

function agentTextFromResponse(data) {
  if (!data) return 'No reply received.'
  for (const key of ['message', 'reply', 'content', 'text']) {
    if (typeof data[key] === 'string') return data[key]
  }
  return 'Got a response, but could not read the message.'
}

export default function ChatSupport({ orderId = null }) {
  const [messages, setMessages] = useState(() => [welcomeMessage(orderId)])
  const [message, setMessage] = useState('')
  const [typing, setTyping] = useState(false)
  const [loadingHistory, setLoadingHistory] = useState(Boolean(orderId))
  const [restored, setRestored] = useState(false)
  const [error, setError] = useState('')
  const logRef = useRef(null)

  useEffect(() => {
    setMessages([welcomeMessage(orderId)])
    setMessage('')
    setError('')
    setRestored(false)
    if (!orderId) {
      setLoadingHistory(false)
      return undefined
    }

    let active = true
    setLoadingHistory(true)
    getOrderChatSupport(orderId)
      .then((data) => {
        if (!active) return
        setMessages(mapHistoryMessages(data.messages || data.history, orderId))
        setRestored(Boolean(data.conversation_id))
      })
      .catch((err) => {
        if (active) setError(err.message || 'Could not load the earlier chat.')
      })
      .finally(() => {
        if (active) setLoadingHistory(false)
      })
    return () => {
      active = false
    }
  }, [orderId])

  useEffect(() => {
    const log = logRef.current
    if (log) log.scrollTo({ top: log.scrollHeight, behavior: 'smooth' })
  }, [messages, typing])

  function sendMessage(event) {
    event.preventDefault()
    submit(message)
  }

  async function submit(raw) {
    const text = raw.trim()
    if (!text || typing || loadingHistory) return

    setError('')
    setMessages((prev) => [...prev, { id: `local-${Date.now()}`, from: 'user', text }])
    setMessage('')
    setTyping(true)
    try {
      const data = orderId
        ? await sendOrderChatSupport(orderId, { message: text })
        : await sendChatSupport({ message: text })
      setMessages((prev) => [
        ...prev,
        { id: `reply-${Date.now()}`, from: 'agent', text: agentTextFromResponse(data) },
      ])
    } catch (err) {
      setError(err.message || 'Could not send the message.')
      setMessages((prev) => [
        ...prev,
        {
          id: `error-${Date.now()}`,
          from: 'agent',
          text: 'Support could not be reached. Try again in a moment.',
        },
      ])
    } finally {
      setTyping(false)
    }
  }

  const busy = typing || loadingHistory
  // Only a brand-new chat (just the welcome bubble) shows the starter prompts
  const showQuickPrompts = !loadingHistory && messages.length === 1 && messages[0].id === 'welcome'
  const status = loadingHistory
    ? 'Loading earlier messages'
    : restored
      ? 'Earlier chat restored'
      : 'Replies in seconds'

  return (
    <section className="chat" aria-label={orderId ? `Support chat for order ${orderId}` : 'Support chat'}>
      <div className="chat-head">
        <h2>{orderId ? `Support, order #${orderId}` : 'Support'}</h2>
        <span>{status}</span>
      </div>

      <div className="chat-log" ref={logRef} aria-live="polite">
        {messages.map((item) => (
          <div key={item.id} className={`bubble ${item.from}`}>
            {item.text}
          </div>
        ))}
        {showQuickPrompts && !typing ? (
          <div className="quick-prompts">
            {QUICK_PROMPTS.map((prompt) => (
              <button key={prompt} type="button" onClick={() => submit(prompt)}>
                {prompt}
              </button>
            ))}
          </div>
        ) : null}
        {busy ? (
          <div className="bubble agent typing" aria-label={typing ? 'Agent is replying' : 'Loading'}>
            <i />
            <i />
            <i />
          </div>
        ) : null}
      </div>

      {error ? <p className="chat-error">{error}</p> : null}

      <form className="chat-form" onSubmit={sendMessage}>
        <label htmlFor={`chat-${orderId || 'all'}`} className="sr-only">
          Message
        </label>
        <input
          id={`chat-${orderId || 'all'}`}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder={orderId ? `Ask about order #${orderId}` : 'Ask about an order'}
          autoComplete="off"
          disabled={loadingHistory}
        />
        <button type="submit" disabled={busy || !message.trim()}>
          Send
        </button>
      </form>
    </section>
  )
}
