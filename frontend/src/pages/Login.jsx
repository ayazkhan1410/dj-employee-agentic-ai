import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { login, saveSession } from '../api'
import AuthShell from '../components/AuthShell'
import PasswordField from '../components/PasswordField'

export default function Login() {
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      saveSession(await login({ email, password }))
      navigate('/home')
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthShell
      title="Your orders and a support agent that checks them"
      lede="Track parcels, cancel an order before it ships and ask the agent about delays or refunds. It looks up the order before it answers."
      band="Sign in"
    >
      <form onSubmit={handleSubmit}>
        <label className="field">
          Email
          <input
            className="input"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoComplete="email"
          />
        </label>
        <PasswordField id="login-password" value={password} onChange={setPassword} autoComplete="current-password" />
        {error ? <p className="error">{error}</p> : null}
        <button className="btn" type="submit" disabled={loading}>
          {loading ? 'Signing in…' : 'Sign in'}
        </button>
        <p className="auth-switch">
          New here? <Link to="/signup">Create an account</Link>
        </p>
      </form>
    </AuthShell>
  )
}
