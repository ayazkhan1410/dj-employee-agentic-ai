import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Drawing } from './DeliveryArt'
import { Barcode } from './ShippingLabel'

function initials(user) {
  const words = (user.name || user.email || '?').split(/[\s@._-]+/).filter(Boolean)
  return words
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join('')
}

// The avatar is a yellow parcel with the user's initials printed on its face.
function Avatar({ user, size = 32 }) {
  return (
    <svg className="avatar" width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <ellipse cx="20" cy="37" rx="15" ry="2.5" className="art-shadow" />
      <polygon points="4,12 10,6 36,6 30,12" fill="#f2cf45" />
      <rect x="4" y="12" width="26" height="23" fill="#f5c518" />
      <polygon points="30,12 36,6 36,29 30,35" fill="#c99e10" />
      <text x="17" y="28" textAnchor="middle" fontSize="11" fontWeight="600" fill="#1c1f24">
        {initials(user)}
      </text>
    </svg>
  )
}

export default function ProfileMenu({ user, onLogout }) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    const close = (event) => {
      if (event.type === 'keydown' && event.key !== 'Escape') return
      if (event.type === 'pointerdown' && rootRef.current?.contains(event.target)) return
      setOpen(false)
    }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('pointerdown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])

  return (
    <div className="profile" ref={rootRef}>
      <button
        type="button"
        className={`profile-chip ${open ? 'open' : ''}`}
        aria-label={`Account menu, ${user.name || user.email}`}
        aria-expanded={open}
        aria-controls="profile-card"
        onClick={() => setOpen((value) => !value)}
      >
        <Avatar user={user} />
        <span className="profile-name">{user.name || user.email}</span>
        <svg className="chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
          <path d="m6 9 6 6 6-6" />
        </svg>
      </button>

      {open ? (
        <div className="profile-card" id="profile-card">
          <div className="label-band">
            <span>Your account</span>
            <span className="num">#{user.id}</span>
          </div>
          <div className="profile-body">
            <div className="profile-who">
              <Avatar user={user} size={64} />
              <div>
                <strong>{user.name || 'No name set'}</strong>
                <span>{user.email}</span>
              </div>
            </div>
            <Barcode text={user.email || String(user.id)} />
            <nav className="profile-links" aria-label="Account">
              <Link to="/orders" onClick={() => setOpen(false)}>
                <Drawing name="parcel" className="link-art" />
                Your orders
              </Link>
              <Link to="/orders?new=1" onClick={() => setOpen(false)}>
                <Drawing name="openbox" className="link-art" />
                New order
              </Link>
              <Link to="/agent-logs" onClick={() => setOpen(false)}>
                <Drawing name="chat" className="link-art" />
                Agent logs
              </Link>
            </nav>
          </div>
          <button type="button" className="profile-logout" onClick={onLogout}>
            Log out
          </button>
        </div>
      ) : null}
    </div>
  )
}
