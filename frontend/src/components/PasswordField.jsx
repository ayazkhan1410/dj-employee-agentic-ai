import { useState } from 'react'

export default function PasswordField({ id, value, onChange, autoComplete, minLength }) {
  const [visible, setVisible] = useState(false)
  return (
    <label className="field" htmlFor={id}>
      Password
      <span className="password-field">
        <input
          id={id}
          className="input"
          type={visible ? 'text' : 'password'}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          required
          minLength={minLength}
          autoComplete={autoComplete}
        />
        <button
          type="button"
          className="text-btn"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? 'Hide password' : 'Show password'}
        >
          {visible ? 'Hide' : 'Show'}
        </button>
      </span>
    </label>
  )
}
