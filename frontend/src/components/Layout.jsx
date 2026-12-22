import { Suspense, useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  CalendarDays,
  ChevronDown,
  ClipboardList,
  Clock3,
  FileCheck2,
  Fingerprint,
  FolderKanban,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react'
import { api, getErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { Avatar, Field, FullScreenLoader, Modal, Spinner } from './ui'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/attendance', label: 'Attendance', icon: Clock3, any: ['attendance.view_attendance', 'attendance.view_all_attendance'] },
  { to: '/corrections', label: 'Corrections', icon: FileCheck2, any: ['attendance.add_attendancecorrection', 'attendance.review_correction'] },
  { to: '/leave', label: 'Leave', icon: CalendarDays, perm: 'leaves.view_leaverequest' },
  { to: '/worklogs', label: 'Work Logs', icon: ClipboardList, perm: 'worklogs.view_worklog' },
  { to: '/projects', label: 'Projects', icon: FolderKanban, perm: 'projects.view_project' },
  { to: '/users', label: 'Users', icon: Users, any: ['accounts.view_user', 'accounts.add_user'] },
  { to: '/roles', label: 'Roles & Permissions', icon: ShieldCheck, perm: 'accounts.manage_roles' },
]

const TITLES = {
  '/': 'Dashboard',
  '/attendance': 'Attendance',
  '/corrections': 'Attendance Corrections',
  '/leave': 'Leave Management',
  '/worklogs': 'Work Logs',
  '/projects': 'Projects',
  '/users': 'User Management',
  '/roles': 'Roles & Permissions',
}

function ChangePasswordModal({ open, onClose }) {
  const toast = useToast()
  const [form, setForm] = useState({ current_password: '', new_password: '', confirm: '' })
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) {
      setForm({ current_password: '', new_password: '', confirm: '' })
      setErrors({})
    }
  }, [open])

  const submit = async (event) => {
    event.preventDefault()
    if (form.new_password !== form.confirm) {
      setErrors({ confirm: 'Passwords do not match.' })
      return
    }
    setSaving(true)
    setErrors({})
    try {
      await api.post('/auth/change-password/', {
        current_password: form.current_password,
        new_password: form.new_password,
      })
      toast.success('Password updated successfully.')
      onClose()
    } catch (error) {
      setErrors({ form: getErrorMessage(error) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Change password"
      subtitle="Use at least 8 characters and avoid common passwords."
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="change-password-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null}
            Update password
          </button>
        </>
      }
    >
      <form id="change-password-form" onSubmit={submit} className="form-grid">
        <Field label="Current password" required>
          <input
            type="password"
            value={form.current_password}
            onChange={(event) => setForm({ ...form, current_password: event.target.value })}
            required
            autoComplete="current-password"
          />
        </Field>
        <Field label="New password" required>
          <input
            type="password"
            value={form.new_password}
            onChange={(event) => setForm({ ...form, new_password: event.target.value })}
            required
            minLength={8}
            autoComplete="new-password"
          />
        </Field>
        <Field label="Confirm new password" required error={errors.confirm}>
          <input
            type="password"
            value={form.confirm}
            onChange={(event) => setForm({ ...form, confirm: event.target.value })}
            required
            autoComplete="new-password"
          />
        </Field>
        {errors.form ? <div className="form-error">{errors.form}</div> : null}
      </form>
    </Modal>
  )
}

export default function Layout() {
  const { user, logout, can, canAny } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [passwordOpen, setPasswordOpen] = useState(false)
  const menuRef = useRef(null)

  useEffect(() => {
    setSidebarOpen(false)
    setMenuOpen(false)
  }, [location.pathname])

  useEffect(() => {
    const onClick = (event) => {
      if (menuRef.current && !menuRef.current.contains(event.target)) setMenuOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const allowed = NAV_ITEMS.filter((item) => {
    if (item.perm) return can(item.perm)
    if (item.any) return canAny.apply(null, item.any)
    return true
  })
  const workspace = allowed.filter((item) => !['/users', '/roles'].includes(item.to))
  const admin = allowed.filter((item) => ['/users', '/roles'].includes(item.to))

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const pageTitle = location.pathname.startsWith('/projects/') ? 'Project details' : TITLES[location.pathname] || 'Attendly'

  const renderNav = (items) =>
    items.map((item) => {
      const Icon = item.icon
      return (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) => 'nav-item' + (isActive ? ' active' : '')}
        >
          <Icon size={19} />
          <span>{item.label}</span>
        </NavLink>
      )
    })

  return (
    <div className="app-shell">
      {sidebarOpen ? <div className="sidebar-scrim" onClick={() => setSidebarOpen(false)} /> : null}
      <aside className={'sidebar' + (sidebarOpen ? ' open' : '')}>
        <div className="sidebar-brand">
          <div className="brand-mark"><Fingerprint size={22} /></div>
          <div className="brand-text">
            <strong>Attendly</strong>
            <span>Attendance Suite</span>
          </div>
          <button type="button" className="icon-btn sidebar-close" onClick={() => setSidebarOpen(false)} aria-label="Close menu">
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          <span className="nav-label">Workspace</span>
          {renderNav(workspace)}
          {admin.length ? (
            <>
              <span className="nav-label nav-label-spaced">Administration</span>
              {renderNav(admin)}
            </>
          ) : null}
        </nav>

        <div className="sidebar-foot">
          <div className="sidebar-user">
            <Avatar name={user ? user.full_name : ''} size="sm" />
            <div>
              <strong>{user ? user.full_name : ''}</strong>
              <span>{user ? user.role_name : ''}</span>
            </div>
          </div>
          <p className="sidebar-version">v1.0 · Local workspace</p>
        </div>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <div className="topbar-left">
            <button type="button" className="icon-btn menu-btn" onClick={() => setSidebarOpen(true)} aria-label="Open menu">
              <Menu size={20} />
            </button>
            <div>
              <h1>{pageTitle}</h1>
              <span className="topbar-date">
                {new Date().toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}
              </span>
            </div>
          </div>

          <div className="topbar-right" ref={menuRef}>
            <button type="button" className="user-trigger" onClick={() => setMenuOpen((value) => !value)}>
              <Avatar name={user ? user.full_name : ''} size="sm" />
              <span className="user-trigger-text">
                <strong>{user ? user.full_name : ''}</strong>
                <small>{user ? user.role_name : ''}</small>
              </span>
              <ChevronDown size={16} />
            </button>
            {menuOpen ? (
              <div className="user-menu">
                <div className="user-menu-head">
                  <strong>{user ? user.full_name : ''}</strong>
                  <span>{user ? user.email : ''}</span>
                  <span className="user-menu-code">{user ? user.employee_code : ''}</span>
                </div>
                <button type="button" onClick={() => { setMenuOpen(false); setPasswordOpen(true) }}>
                  <KeyRound size={16} /> Change password
                </button>
                <button type="button" className="danger" onClick={handleLogout}>
                  <LogOut size={16} /> Sign out
                </button>
              </div>
            ) : null}
          </div>
        </header>

        <main className="page-wrap">
          <Suspense fallback={<FullScreenLoader />}>
            <Outlet />
          </Suspense>
        </main>
      </div>

      <ChangePasswordModal open={passwordOpen} onClose={() => setPasswordOpen(false)} />
    </div>
  )
}
