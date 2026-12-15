import Footer from './Footer'
import Header from './Header'

export default function AppLayout({ children, user, onLogout }) {
  return (
    <div className="app">
      <a className="sr-only skip" href="#main">
        Skip to content
      </a>
      <Header user={user} onLogout={onLogout} />
      <main id="main" className="main">
        {children}
      </main>
      <Footer />
    </div>
  )
}
