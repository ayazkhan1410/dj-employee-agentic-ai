const moneyFormat = new Intl.NumberFormat(undefined, {
  style: 'currency',
  currency: 'USD',
})

export function money(value) {
  const amount = Number(value)
  return Number.isFinite(amount) ? moneyFormat.format(amount) : '—'
}

export function shortDate(value) {
  if (!value) return ''
  return new Date(value).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
  })
}

export function dateTime(value) {
  if (!value) return ''
  return new Date(value).toLocaleString(undefined, {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}
