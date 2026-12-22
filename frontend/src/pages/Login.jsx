import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, Eye, EyeOff, Fingerprint, LockKeyhole, ShieldCheck, TimerReset, UserRound } from 'lucide-react'
import { getErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { Spinner } from '../components/ui'

const DEMO_ACCOUNTS = [
  { label: 'Administrator', username: 'admin', password: 'Admin@12345' },
  { label: 'Supervisor', username: 'supervisor', password: 'Password@123' },
  { label: 'Project Manager', username: 'manager', password: 'Password@123' },
  { label: 'Employee', username: 'emp01', password: 'Password@123' },
]

export default function Login() {
  const { user, loading, login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ username: '', password: '' })
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!loading && user) navigate('/', { replace: true })
  }, [user, loading, navigate])

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(form.username.trim(), form.password)
      navigate('/', { replace: true })
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-visual">
        <div className="auth-brand">
          <div className="brand-mark light"><Fingerprint size={24} /></div>
          <div>
            <strong>Attendly</strong>
            <span>Attendance Management System</span>
          </div>
        </div>

        <div className="auth-hero">
          <span className="auth-eyebrow">Built for focused teams</span>
          <h1>Every hour, every project, accounted for.</h1>
          <p>
            A single workspace for attendance, breaks, leave, project assignments and daily work logs —
            with clear approvals and role-based access.
          </p>

          <div className="auth-features">
            <div className="auth-feature">
              <TimerReset size={19} />
              <div>
                <strong>Accurate time tracking</strong>
                <span>Check-in, breaks and work hours calculated automatically.</span>
              </div>
            </div>
            <div className="auth-feature">
              <ShieldCheck size={19} />
              <div>
                <strong>Role-based control</strong>
                <span>Everyone sees exactly the modules they are permitted to use.</span>
              </div>
            </div>
            <div className="auth-feature">
              <LockKeyhole size={19} />
              <div>
                <strong>Simple approvals</strong>
                <span>Missed attendance and leave requests routed to the right reviewer.</span>
              </div>
            </div>
          </div>
        </div>

        <p className="auth-visual-foot">Secure local deployment · Django REST · React</p>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <div className="auth-card-head">
            <span className="auth-mobile-brand"><Fingerprint size={20} /> Attendly</span>
            <h2>Welcome back</h2>
            <p>Sign in with your work account to continue.</p>
          </div>

          <form onSubmit={submit} className="auth-form">
            <label htmlFor="username">Username or email</label>
            <div className="input-icon">
              <UserRound size={17} />
              <input
                id="username"
                type="text"
                value={form.username}
                onChange={(event) => setForm({ ...form, username: event.target.value })}
                placeholder="e.g. emp01"
                autoComplete="username"
                required
              />
            </div>

            <label htmlFor="password">Password</label>
            <div className="input-icon">
              <LockKeyhole size={17} />
              <input
                id="password"
                type={showPassword ? 'text' : 'password'}
                value={form.password}
                onChange={(event) => setForm({ ...form, password: event.target.value })}
                placeholder="Enter your password"
                autoComplete="current-password"
                required
              />
              <button
                type="button"
                className="input-icon-action"
                onClick={() => setShowPassword((value) => !value)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>

            {error ? <div className="form-error">{error}</div> : null}

            <button type="submit" className="btn btn-primary btn-block btn-lg" disabled={submitting}>
              {submitting ? <Spinner size={18} /> : null}
              Sign in
              {!submitting ? <ArrowRight size={17} /> : null}
            </button>
          </form>

          {import.meta.env.DEV ? (
            <div className="demo-accounts">
              <span>Demo accounts</span>
              <div className="demo-grid">
                {DEMO_ACCOUNTS.map((account) => (
                  <button
                    key={account.username}
                    type="button"
                    onClick={() => setForm({ username: account.username, password: account.password })}
                  >
                    <strong>{account.label}</strong>
                    <small>{account.username}</small>
                  </button>
                ))}
              </div>
              <p>Click a role to fill its demo credentials.</p>
            </div>
          ) : null}
        </div>
      </section>
    </div>
  )
}
