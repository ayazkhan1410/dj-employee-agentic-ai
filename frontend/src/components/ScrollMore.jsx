import { useEffect, useRef } from 'react'

// Footer that loads the next page when it scrolls into view.
export default function ScrollMore({ shown, total, hasMore, loading, error, onMore }) {
  const ref = useRef(null)

  useEffect(() => {
    if (!hasMore || loading || error || !ref.current) return undefined
    const observer = new IntersectionObserver(([entry]) => entry.isIntersecting && onMore(), { rootMargin: '300px' })
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [hasMore, loading, error, onMore])

  return (
    <div className="activity-pages" ref={ref}>
      <span aria-live="polite">
        {error ? error : loading && shown ? 'Loading more…' : shown ? `Showing ${shown} of ${total}` : '0 results'}
      </span>
      {error && <button type="button" className="btn quiet small" onClick={onMore}>Try again</button>}
    </div>
  )
}
