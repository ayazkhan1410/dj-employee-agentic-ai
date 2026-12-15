import { Link } from 'react-router-dom'
import { shortDate } from '../format'
import { Drawing, StepArt } from './DeliveryArt'

const STEPS = ['pending', 'processing', 'shipped', 'delivered']
const STEP_LABELS = ['Placed', 'Processing', 'Shipped', 'Delivered']

// Bars are derived from the tracking text, so each parcel gets its own code.
// shortcut: decorative, not a scannable Code 128; swap in a real encoder if labels get printed.
function barcodeBars(text) {
  const bars = []
  let x = 0
  for (const ch of text || 'AI-EMPLOYEE') {
    const code = ch.charCodeAt(0)
    for (let bit = 0; bit < 3; bit += 1) {
      const width = ((code >> bit) & 1) + 1
      bars.push({ x, width })
      x += width + (((code >> (bit + 3)) & 1) + 1)
    }
  }
  return { bars, width: x }
}

export function Barcode({ text }) {
  const { bars, width } = barcodeBars(text)
  return (
    <svg className="barcode" viewBox={`0 0 ${width} 10`} preserveAspectRatio="none" aria-hidden="true">
      {bars.map((bar) => (
        <rect key={bar.x} x={bar.x} y="0" width={bar.width} height="10" fill="currentColor" />
      ))}
    </svg>
  )
}

// Long plain codes read easier in groups of four; codes with their own separators stay as typed.
function spaced(tracking) {
  const compact = tracking.replace(/\s+/g, '')
  if (compact.length < 10 || /[^A-Za-z0-9]/.test(compact)) return tracking
  return compact.replace(/(.{4})(?=.)/g, '$1 ')
}

export default function ShippingLabel({ order, linkToOrder = false }) {
  const cancelled = order.status === 'cancelled'
  const reached = STEPS.indexOf(order.status)
  const carrier = order.carrier_display || 'Carrier not set yet'

  return (
    <section className={`card label-card ${cancelled ? 'cancelled' : ''}`} aria-label={`Shipping label for order ${order.id}`}>
      <div className="label-band">
        <span>{carrier}</span>
        {linkToOrder ? (
          <Link to={`/orders/${order.id}`} className="num">
            Order #{order.id}
          </Link>
        ) : (
          <span className="num">Order #{order.id}</span>
        )}
      </div>
      <div className="label-body">
        <dl className="label-route">
          <div>
            <dt>Ship to</dt>
            <dd>{order.shipping_address || 'No address on this order'}</dd>
          </div>
          <div>
            <dt>Contact</dt>
            <dd className="num">{order.customer_phone || 'No phone'}</dd>
          </div>
        </dl>
        <Barcode text={order.tracking_number || `ORDER-${order.id}`} />
        {order.tracking_number ? (
          <div className="tracking">{spaced(order.tracking_number)}</div>
        ) : (
          <div className="tracking none">Tracking number appears once it ships</div>
        )}
        {cancelled ? (
          <div className="cancel-note">
            <Drawing name="cancelled" live className="cancel-art" />
            <p>This order was cancelled on {shortDate(order.updated_at)}. Nothing will ship.</p>
          </div>
        ) : (
          <ol className="steps">
            {STEP_LABELS.map((label, index) => {
              const done = index <= reached
              const current = index === reached
              let note = ''
              if (index === 0) note = shortDate(order.created_at)
              else if (current) note = shortDate(order.updated_at)
              return (
                <li
                  key={label}
                  className={`${done ? 'done' : ''} ${current ? 'current' : ''}`}
                  style={{ '--i': index }}
                  aria-current={current ? 'step' : undefined}
                >
                  <StepArt index={index} live={current} />
                  {label}
                  {note ? <small>{note}</small> : null}
                </li>
              )
            })}
          </ol>
        )}
      </div>
    </section>
  )
}
