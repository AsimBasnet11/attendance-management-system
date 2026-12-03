import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, clearTokens, setTokens } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const loadMe = useCallback(async () => {
    if (!localStorage.getItem('access')) {
      setLoading(false)
      return
    }
    try {
      const { data } = await api.get('/auth/me/')
      setUser(data)
    } catch (error) {
      clearTokens()
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadMe()
  }, [loadMe])

  const login = useCallback(async (username, password) => {
    const { data } = await api.post('/auth/login/', { username, password })
    setTokens(data.access, data.refresh)
    setUser(data.user)
    return data.user
  }, [])

  const logout = useCallback(async () => {
    const refresh = localStorage.getItem('refresh')
    try {
      if (refresh) await api.post('/auth/logout/', { refresh })
    } catch (error) {
      // Token may already be expired; clear locally regardless.
    }
    clearTokens()
    setUser(null)
  }, [])

  const refreshUser = useCallback(async () => {
    const { data } = await api.get('/auth/me/')
    setUser(data)
    return data
  }, [])

  const can = useCallback(
    (permission) => {
      if (!user) return false
      if (user.is_superuser) return true
      return (user.permissions || []).includes(permission)
    },
    [user]
  )

  const canAny = useCallback(
    (...permissions) => permissions.some((permission) => can(permission)),
    [can]
  )

  const value = useMemo(
    () => ({ user, loading, login, logout, refreshUser, can, canAny }),
    [user, loading, login, logout, refreshUser, can, canAny]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
