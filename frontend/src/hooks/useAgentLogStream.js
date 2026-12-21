import { useEffect } from 'react'
import { openAgentLogStream } from '../api'

export default function useAgentLogStream(enabled, setRefresh, setStatus) {
  useEffect(() => {
    if (!enabled) return
    const stream = openAgentLogStream()
    let timer
    function scheduleRefresh() {
      // Group bursts of logs without delaying updates during long agent runs.
      timer ??= setTimeout(() => {
        timer = undefined
        setRefresh(value => value + 1)
      }, 250)
    }
    stream.onopen = () => {
      setStatus?.('Live')
      scheduleRefresh()
    }
    stream.addEventListener('agent_log_created', scheduleRefresh)
    stream.addEventListener('chat_message_created', scheduleRefresh)
    stream.onerror = () => {
      setStatus?.(stream.readyState === stream.CLOSED ? 'Offline' : 'Reconnecting')
    }
    return () => {
      stream.close()
      clearTimeout(timer)
    }
  }, [enabled, setRefresh, setStatus])
}
