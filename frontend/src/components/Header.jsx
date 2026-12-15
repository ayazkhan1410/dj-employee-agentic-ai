import { Link, NavLink } from 'react-router-dom'
import useTheme from '../hooks/useTheme'

const APP_LINKS = [
  ['/home', 'Overview'],
  ['/orders', 'Orders'],
  ['/agent-logs', 'Agent logs'],
]

const AUTH_LINKS = [
  ['/login', 'Sign in'],
  ['/signup', 'Create account'],
]

function ThemeIcon({ dark }) {
  return dark ? (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </svg>
  ) : (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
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
          {user ? <span className="user-name">{user.name || user.email}</span> : null}
          <button
            type="button"
            className="icon-btn"
            onClick={toggleTheme}
            aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'}
            title={dark ? 'Light theme' : 'Dark theme'}
          >
            <ThemeIcon dark={dark} />
          </button>
          {user && onLogout ? (
            <button type="button" className="text-btn" onClick={onLogout}>
              Log out
            </button>
          ) : null}
        </div>
      </div>
    </header>
  )
}
