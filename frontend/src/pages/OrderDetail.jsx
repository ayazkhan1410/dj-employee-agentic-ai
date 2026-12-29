import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getOrder, patchOrder } from '../api'
import AppLayout from '../components/AppLayout'
import ChatSupport from '../components/ChatSupport'
import ShippingLabel from '../components/ShippingLabel'
import StatusBadge, { canCancel, getStatusMeta } from '../components/StatusBadge'
import { dateTime, money } from '../format'
import useSession from '../hooks/useSession'
import { EmptyState, Loading } from '../components/DeliveryArt'

export default function OrderDetail() {
  const { id } = useParams()
  const { user, logout } = useSession()
  const [order, setOrder] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!user || !id) return undefined
    let active = true
    setLoading(true)
    getOrder(id)
      .then((data) => active && setOrder(data))
      .catch((err) => active && setError(err.message))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [user, id])

  if (!user) return null

  async function handleCancel() {
    if (!window.confirm(`Cancel order #${id}? This cannot be undone.`)) return
    setError('')
    try {
      setOrder(await patchOrder(id, { status: 'cancelled' }))
    } catch (err) {
      setError(err.message)
    }
  }

  const items = order?.items || []

  return (
    <AppLayout user={user} onLogout={logout}>
      <div className="page-head">
        <div>
          <Link to="/orders" className="back-link">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <path d="m15 18-6-6 6-6" />
            </svg>
            All orders
          </Link>
          <h1 className="display">Order #{id}</h1>
          {order ? (
            <p className="lede num">
              {money(order.total_amount)}, {getStatusMeta(order.status).label.toLowerCase()}, placed{' '}
              {dateTime(order.created_at)}
            </p>
          ) : null}
        </div>
      </div>

      {error ? <p className="error">{error}</p> : null}
      {loading ? <Loading>Loading order…</Loading> : null}

      {order ? (
        <>
          <div className="feature-row">
            <ShippingLabel order={order} />
            <ChatSupport orderId={order.id} />
          </div>

          <div className="detail-grid">
            <section className="section detail-facts" aria-labelledby="facts-title">
              <h2 id="facts-title" className="section-title">
                Details
              </h2>
              <dl className="card facts">
                <div>
                  <dt>Status</dt>
                  <dd>
                    <StatusBadge status={order.status} />
                    {canCancel(order.status) ? (
                      <button type="button" className="text-btn danger" onClick={handleCancel}>
                        Cancel order
                      </button>
                    ) : null}
                  </dd>
                </div>
                <div>
                  <dt>Carrier</dt>
                  <dd>{order.carrier_display || '—'}</dd>
                </div>
                <div>
                  <dt>Tracking</dt>
                  <dd className="num">{order.tracking_number || '—'}</dd>
                </div>
                <div>
                  <dt>Phone</dt>
                  <dd className="num">{order.customer_phone || '—'}</dd>
                </div>
                <div>
                  <dt>Last update</dt>
                  <dd className="num">{dateTime(order.updated_at)}</dd>
                </div>
              </dl>
            </section>

            <section className="section detail-items" aria-labelledby="items-title">
              <h2 id="items-title" className="section-title">
                Items
              </h2>
              {items.length ? (
                <div className="card table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Product</th>
                        <th className="right">Qty</th>
                        <th className="right">Price</th>
                      </tr>
                    </thead>
                    <tbody>
                      {items.map((item) => (
                        <tr key={item.id}>
                          <td>{item.product_name || `Product #${item.product}`}</td>
                          <td className="right">{item.quantity}</td>
                          <td className="right">{money(item.price)}</td>
                        </tr>
                      ))}
                    </tbody>
                    <tfoot>
                      <tr>
                        <th scope="row">Order total</th>
                        <td />
                        <td className="right strong">
                          {money(order.total_amount)}
                        </td>
                      </tr>
                    </tfoot>
                  </table>
                </div>
              ) : (
                <EmptyState>No line items on this order.</EmptyState>
              )}
            </section>
          </div>
        </>
      ) : null}
    </AppLayout>
  )
}
