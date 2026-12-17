import { useCallback, useEffect, useRef, useState } from 'react'

// Loads page 1, then appends further pages on demand (see ScrollMore).
// `pick(data)` returns { items, total }; `first` keeps the latest page-1 response for headers/summaries.
export default function useInfiniteActivity(fetchData, params, { pageParam = 'page', pick, refresh = 0 }) {
  const key = JSON.stringify([params, pageParam, refresh])
  const [state, setState] = useState({ key: null, items: [], total: 0, page: 0 })
  const [first, setFirst] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const live = useRef({})
  const controller = useRef(null)
  const busy = useRef(false)
  live.current = { fetchData, pick, key, page: state.page }

  const fetchPage = useCallback(async page => {
    const { fetchData, pick, key } = live.current
    const { signal } = controller.current
    const [query, param] = JSON.parse(key)
    busy.current = true
    setLoading(true)
    setError('')
    try {
      const data = await fetchData({ ...query, [param]: page }, signal)
      if (signal.aborted) return
      const { items, total } = pick(data)
      if (page === 1) setFirst(data)
      setState(prev => ({ key, page, total, items: page === 1 ? items : [...prev.items, ...items] }))
    } catch (err) {
      if (!signal.aborted) setError(err.message)
    } finally {
      if (!signal.aborted) {
        busy.current = false
        setLoading(false)
      }
    }
  }, [])

  useEffect(() => {
    controller.current = new AbortController()
    busy.current = false
    fetchPage(1)
    return () => controller.current.abort()
  }, [key, fetchPage])

  const ready = state.key === key
  const items = ready ? state.items : []
  const total = ready ? state.total : 0
  const loadMore = useCallback(() => {
    if (!busy.current) fetchPage(live.current.page + 1)
  }, [fetchPage])

  return { first, items, total, ready, loading, error, hasMore: ready && items.length < total, loadMore }
}
