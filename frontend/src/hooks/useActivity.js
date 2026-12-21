import { useEffect, useState } from 'react'

export default function useActivity(fetchData, params, refresh = 0) {
  const [state, setState] = useState({})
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
    }

    load()
    return () => controller.abort()
  }, [fetchData, key, refresh])

  return state.key === key ? state : {}
}
