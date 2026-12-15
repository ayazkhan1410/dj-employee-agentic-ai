import { Link, NavLink } from 'react-router-dom'
import useTheme from '../hooks/useTheme'
import ProfileMenu from './ProfileMenu'

const APP_LINKS = [
  ['/home', 'Overview'],
  ['/orders', 'Orders'],
  ['/agent-logs', 'Agent logs'],
]

const AUTH_LINKS = [
  ['/login', 'Sign in'],
  ['/signup', 'Create account'],
]

function Sun() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
  )
}

function Moon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z" />
    </svg>
  )
}

export default function Header({ user, onLogout }) {
  const { theme, toggleTheme } = useTheme()
  const links = user ? APP_LINKS : AUTH_LINKS
  const dark = theme === 'dark'

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link to={user ? '/home' : '/login'} className="brand">
          <span className="brand-mark" aria-hidden="true" />
          AI Employee
        </Link>
        <nav className="nav" aria-label="Primary">
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} className={({ isActive }) => (isActive ? 'active' : '')}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="topbar-actions">
          <button
            type="button"
            role="switch"
            aria-checked={dark}
            aria-label="Dark theme"
            className={`theme-switch ${dark ? 'dark' : ''}`}
            onClick={toggleTheme}
          >
            <Sun />
            <Moon />
            <span className="theme-knob" aria-hidden="true" />
          </button>
          {user && onLogout ? <ProfileMenu user={user} onLogout={onLogout} /> : null}
        </div>
      </div>
    </header>
  )
}
