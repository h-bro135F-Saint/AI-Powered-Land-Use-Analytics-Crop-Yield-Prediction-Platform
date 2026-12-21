import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../services/api'

const AuthContext = createContext(null)

// The last profile loaded, kept so the installed app can open with no signal
// (field notes work offline). Cleared on log out and when the token is refused.
const CACHED = 'ty_user'
const cachedUser = () => {
  try { return JSON.parse(localStorage.getItem(CACHED)) } catch { return null }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!localStorage.getItem('ty_token'))
  // Set when the profile could not be loaded for a reason other than a bad
  // token (rate limit, server error, no connection): the session is kept.
  const [failed, setFailed] = useState(false)
  // True when the profile shown is the saved copy because the server could not be reached.
  const [offline, setOffline] = useState(false)

  const loadMe = useCallback(async () => {
    if (!localStorage.getItem('ty_token')) return setLoading(false)
    setLoading(true)
    try {
      const me = (await api.get('/api/auth/me')).data
      localStorage.setItem(CACHED, JSON.stringify(me))
      setUser(me)
      setFailed(false)
      setOffline(false)
    } catch (e) {
      if (e?.response?.status === 401) {
        localStorage.removeItem('ty_token')
        localStorage.removeItem(CACHED)
      } else if (!e?.response && cachedUser()) {
        // No connection: carry on with the saved profile.
        setUser(cachedUser())
        setOffline(true)
      } else setFailed(true)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadMe() }, [loadMe])
  // Opened offline with the saved profile: refresh it once the connection is back.
  useEffect(() => {
    if (!offline) return
    window.addEventListener('online', loadMe)
    return () => window.removeEventListener('online', loadMe)
  }, [offline, loadMe])

  const login = async (email, password) => {
    const { data } = await api.post('/api/auth/login', { email, password })
    localStorage.setItem('ty_token', data.access_token)
    await loadMe()
  }
  const register = async (payload) => {
    await api.post('/api/auth/register', payload)
    await login(payload.email, payload.password)
  }
  const logout = () => {
    localStorage.removeItem('ty_token')
    localStorage.removeItem(CACHED)
    setUser(null)
    setFailed(false)
    setOffline(false)
  }
  return <AuthContext.Provider value={{ user, loading, failed, offline, retry: loadMe, login, register, logout }}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
