import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getDashboard } from '../api'
import AppLayout from '../components/AppLayout'
import ChatSupport from '../components/ChatSupport'
import ShippingLabel from '../components/ShippingLabel'
import StatusBadge from '../components/StatusBadge'
import { money, shortDate } from '../format'
import useSession from '../hooks/useSession'
import { EmptyState, Loading } from '../components/DeliveryArt'

const FEATURE_ORDER = ['shipped', 'processing', 'pending']

function pickFeatured(orders) {
  for (const status of FEATURE_ORDER) {
    const match = orders.find((order) => order.status === status)
    if (match) return match
  }
  return orders[0] || null
}

function headline(summary) {
  if (!summary) return 'Your orders'
  const count = summary.order_count
  const orders = `${count} ${count === 1 ? 'order' : 'orders'}`
  const moving = summary.shipped_count
  return moving ? `${orders}, ${moving} on the road` : `${orders}, none on the road`
}

export default function Home() {
  const { user, logout } = useSession()
  const [dashboard, setDashboard] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!user) return undefined
    let active = true
    getDashboard()
      .then((data) => active && setDashboard(data))
      .catch((err) => active && setError(err.message))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [user])

  if (!user) return null

  const summary = dashboard?.summary
  const recent = dashboard?.recent_orders || []
  const featured = pickFeatured(recent)
  const today = new Date().toLocaleDateString(undefined, {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })

  return (
    <AppLayout user={user} onLogout={logout}>
      <div className="page-head">
        <div>
          <h1 className="display">{loading ? 'Your orders' : headline(summary)}</h1>
          <p className="lede">
            {today}. Ask the support agent anything about a parcel, a refund or a delay.
          </p>
        </div>
        <Link to="/orders?new=1" className="btn">
          New order
        </Link>
      </div>

      {error ? <p className="error">{error}</p> : null}
      {loading ? <Loading>Loading your orders…</Loading> : null}

      {!loading && !error && recent.length === 0 ? (
        <EmptyState>
          No orders yet. <Link to="/orders?new=1">Create your first order</Link> to track it here.
        </EmptyState>
      ) : null}

      {featured ? (
        <div className="feature-row">
          <ShippingLabel order={featured} linkToOrder />
          <ChatSupport orderId={featured.id} />
        </div>
      ) : null}

      {recent.length ? (
        <section className="section" aria-labelledby="recent-title">
          <div className="section-head">
            <h2 id="recent-title" className="section-title">
              Recent orders
            </h2>
            <Link to="/orders">All orders</Link>
          </div>
          <div className="card table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Order</th>
                  <th>Placed</th>
                  <th>Carrier</th>
                  <th>Tracking</th>
                  <th>Status</th>
                  <th className="right">Total</th>
                </tr>
              </thead>
              <tbody>
                {recent.map((order) => (
                  <tr key={order.id}>
                    <td>
                      <Link to={`/orders/${order.id}`} className="order-link">
                        #{order.id}
                      </Link>
                    </td>
                    <td className="soft">{shortDate(order.created_at)}</td>
                    <td>{order.carrier_display || '—'}</td>
                    <td className="soft">{order.tracking_number || '—'}</td>
                    <td>
                      <StatusBadge status={order.status} />
                    </td>
                    <td className="right">{money(order.total_amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </AppLayout>
  )
}
