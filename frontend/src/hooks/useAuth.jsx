import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!localStorage.getItem('ty_token'))

  const loadMe = useCallback(async () => {
    if (!localStorage.getItem('ty_token')) return setLoading(false)
    try {
      setUser((await api.get('/api/auth/me')).data)
    } catch {
      localStorage.removeItem('ty_token')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadMe() }, [loadMe])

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
    setUser(null)
  }
  return <AuthContext.Provider value={{ user, loading, login, register, logout }}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
