import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { createOrder, deleteOrder, listOrders, patchOrder } from '../api'
import AppLayout from '../components/AppLayout'
import { getStatusMeta } from '../components/StatusBadge'
import StatusSelect from '../components/StatusSelect'
import { money, shortDate } from '../format'
import useSession from '../hooks/useSession'
import { EmptyState, Loading, StatusArt } from '../components/DeliveryArt'

const STATUS_OPTIONS = ['pending', 'processing', 'shipped', 'delivered', 'cancelled']
const CARRIERS = [
  ['dhl', 'DHL'],
  ['ups', 'UPS'],
  ['fedex', 'FedEx'],
  ['usps', 'USPS'],
  ['other', 'Other'],
]
const PAGE_SIZE = 5

const EMPTY_FORM = {
  carrier: 'dhl',
  tracking_number: '',
  shipping_address: '',
  customer_phone: '',
  total_amount: '',
  status: 'pending',
}

export default function Orders() {
  const { user, logout } = useSession()
  const [searchParams, setSearchParams] = useSearchParams()

  const [orders, setOrders] = useState([])
  const [count, setCount] = useState(0)
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState(searchParams.get('status') || '')
  const [carrier, setCarrier] = useState('')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [ordering, setOrdering] = useState('-created_at')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [form, setForm] = useState(EMPTY_FORM)
  const [saving, setSaving] = useState(false)
  const creating = searchParams.get('new') === '1'

  const loadOrders = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await listOrders({
        page,
        page_size: PAGE_SIZE,
        status,
        carrier,
        search: query,
        ordering,
      })
      setOrders(data.results || [])
      setCount(data.count || 0)
    } catch (err) {
      setError(err.message)
      setOrders([])
      setCount(0)
    } finally {
      setLoading(false)
    }
  }, [page, status, carrier, query, ordering])

  useEffect(() => {
    if (user) loadOrders()
  }, [user, loadOrders])

  if (!user) return null

  const totalPages = Math.max(1, Math.ceil(count / PAGE_SIZE))

  function setCreating(open) {
    const next = new URLSearchParams(searchParams)
    if (open) next.set('new', '1')
    else next.delete('new')
    setSearchParams(next, { replace: true })
  }

  function update(field) {
    return (event) => setForm({ ...form, [field]: event.target.value })
  }

  async function handleCreate(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      await createOrder(form)
      setForm(EMPTY_FORM)
      setCreating(false)
      if (page === 1) await loadOrders()
      else setPage(1)
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function handleStatusChange(orderId, nextStatus) {
    try {
      await patchOrder(orderId, { status: nextStatus })
      await loadOrders()
    } catch (err) {
      setError(err.message)
    }
  }

  async function handleDelete(orderId) {
    if (!window.confirm(`Delete order #${orderId}? This cannot be undone.`)) return
    try {
      await deleteOrder(orderId)
      await loadOrders()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <AppLayout user={user} onLogout={logout}>
      <div className="page-head">
        <div>
          <h1 className="display">
            {count} {count === 1 ? 'order' : 'orders'}
          </h1>
          <p className="lede">Search, filter by status or carrier, and open an order to chat about it.</p>
        </div>
        <button type="button" className={`btn ${creating ? 'quiet' : ''}`} onClick={() => setCreating(!creating)}>
          {creating ? 'Close form' : 'New order'}
        </button>
      </div>

      {creating ? (
        <form className="card create-panel" onSubmit={handleCreate}>
          <h2>New order</h2>
          <div className="form-grid">
            <label className="field">
              Carrier
              <select className="select" value={form.carrier} onChange={update('carrier')}>
                {CARRIERS.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              Tracking number
              <input className="input" value={form.tracking_number} onChange={update('tracking_number')} />
            </label>
            <label className="field">
              Phone
              <input className="input" type="tel" value={form.customer_phone} onChange={update('customer_phone')} />
            </label>
            <label className="field">
              Total amount
              <input
                className="input"
                inputMode="decimal"
                pattern="\d+(\.\d{1,2})?"
                placeholder="0.00"
                value={form.total_amount}
                onChange={update('total_amount')}
                required
              />
            </label>
            <label className="field">
              Status
              <select className="select" value={form.status} onChange={update('status')}>
                {STATUS_OPTIONS.map((value) => (
                  <option key={value} value={value}>
                    {getStatusMeta(value).label}
                  </option>
                ))}
              </select>
            </label>
            <label className="field wide">
              Shipping address
              <input className="input" value={form.shipping_address} onChange={update('shipping_address')} />
            </label>
          </div>
          <div className="form-actions">
            <button type="submit" className="btn" disabled={saving}>
              {saving ? 'Creating…' : 'Create order'}
            </button>
            <button type="button" className="btn quiet" onClick={() => setCreating(false)}>
              Cancel
            </button>
          </div>
        </form>
      ) : null}

      <section className="section" aria-label="Orders">
        <form
          className="toolbar"
          role="search"
          onSubmit={(e) => {
            e.preventDefault()
            setPage(1)
            setQuery(search.trim())
          }}
        >
          <label className="sr-only" htmlFor="order-search">
            Search orders
          </label>
          <input
            id="order-search"
            className="input"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tracking, address or phone"
          />
          <select
            className="select"
            aria-label="Status"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All statuses</option>
            {STATUS_OPTIONS.map((value) => (
              <option key={value} value={value}>
                {getStatusMeta(value).label}
              </option>
            ))}
          </select>
          <select
            className="select"
            aria-label="Carrier"
            value={carrier}
            onChange={(e) => {
              setCarrier(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All carriers</option>
            {CARRIERS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <select className="select" aria-label="Sort" value={ordering} onChange={(e) => setOrdering(e.target.value)}>
            <option value="-created_at">Newest first</option>
            <option value="created_at">Oldest first</option>
            <option value="-total_amount">Highest total</option>
            <option value="total_amount">Lowest total</option>
            <option value="status">Status</option>
          </select>
          <button type="submit" className="btn quiet">
            Search
          </button>
        </form>

        {error ? <p className="error">{error}</p> : null}

        {orders.length ? (
          <div className="card table-wrap" aria-busy={loading}>
            <table className="table">
              <thead>
                <tr>
                  <th>Order</th>
                  <th>Placed</th>
                  <th>Carrier and tracking</th>
                  <th className="right">Total</th>
                  <th>Status</th>
                  <th>
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr key={order.id}>
                    <td>
                      <Link to={`/orders/${order.id}`} className="order-link">
                        #{order.id}
                      </Link>
                    </td>
                    <td className="soft">{shortDate(order.created_at)}</td>
                    <td>
                      {order.carrier_display || '—'}
                      {order.tracking_number ? <span className="soft"> {order.tracking_number}</span> : null}
                    </td>
                    <td className="right">{money(order.total_amount)}</td>
                    <td className="status-cell">
                      <StatusArt status={order.status} />
                      <StatusSelect
                        value={order.status}
                        label={`Status of order ${order.id}`}
                        onChange={(next) => handleStatusChange(order.id, next)}
                      />
                    </td>
                    <td>
                      <div className="row-actions">
                        <Link to={`/orders/${order.id}`} className="btn quiet small">
                          Open
                        </Link>
                        <button type="button" className="text-btn danger" onClick={() => handleDelete(order.id)}>
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        {loading && !orders.length ? <Loading>Loading orders…</Loading> : null}
        {!loading && !error && orders.length === 0 ? (
          <EmptyState>No orders match these filters.</EmptyState>
        ) : null}

        <div className="pager">
          <button type="button" className="text-btn" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Previous
          </button>
          <span className="num">
            Page {page} of {totalPages}
          </span>
          <button
            type="button"
            className="text-btn"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
          </button>
        </div>
      </section>
    </AppLayout>
  )
}
