import { StatusArt } from './DeliveryArt'

const STATUS_META = {
  pending: { label: 'Pending', tone: 'pending' },
  processing: { label: 'Processing', tone: 'processing' },
  shipped: { label: 'Shipped', tone: 'shipped' },
  delivered: { label: 'Delivered', tone: 'delivered' },
  cancelled: { label: 'Cancelled', tone: 'cancelled' },
}

export function getStatusMeta(status) {
  return STATUS_META[status] || { label: status || 'Unknown', tone: 'pending' }
}

// The API allows cancelling only before shipping.
export const canCancel = (status) => status === 'pending' || status === 'processing'

export default function StatusBadge({ status }) {
  const meta = getStatusMeta(status)
  return (
    <span className={`status has-art ${meta.tone}`}>
      <StatusArt status={status} />
      {meta.label}
    </span>
  )
}
