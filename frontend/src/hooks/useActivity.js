import { useEffect, useRef, useState } from 'react'

export default function useActivity(fetchData, params, refresh = 0, live = false) {
  const [state, setState] = useState({})
  const timer = useRef()
  const key = JSON.stringify(params)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller

    async function load() {
      try {
        const data = await fetchData(JSON.parse(key), signal)
        if (!signal.aborted) setState({ key, data })
      } catch (error) {
        if (!signal.aborted) setState({ key, error: error.message })
      }
      if (live && !signal.aborted) timer.current = setTimeout(poll, 12000)
    }

    function poll() {
      if (document.hidden) timer.current = setTimeout(poll, 12000)
      else load()
    }

    load()
    return () => {
      controller.abort()
      clearTimeout(timer.current)
    }
  }, [fetchData, key, refresh, live])

  return state.key === key ? state : {}
}
