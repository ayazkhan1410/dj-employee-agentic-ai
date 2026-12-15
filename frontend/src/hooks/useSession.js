import { useEffect, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'

function readUser() {
  try {
    return JSON.parse(localStorage.getItem('user') || 'null')
  } catch {
    return null
  }
}

// Signed-in user from localStorage; sends visitors without one to /login.
export default function useSession() {
  const navigate = useNavigate()
  const user = useMemo(() => readUser(), [])

  useEffect(() => {
    if (!user) navigate('/login', { replace: true })
  }, [user, navigate])

  function logout() {
    localStorage.removeItem('access')
    localStorage.removeItem('refresh')
    localStorage.removeItem('user')
    navigate('/login')
  }

  return { user, logout }
}
