import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { FullScreenLoader } from './ui'

export function RequireAuth({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <FullScreenLoader />
  if (!user) return <Navigate to="/login" replace />
  return children
}

export function RequirePerm({ perm, any, children }) {
  const { can, canAny } = useAuth()
  const allowed = perm ? can(perm) : canAny.apply(null, any || [])
  if (!allowed) return <Navigate to="/" replace />
  return children
}
