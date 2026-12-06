import { useEffect, useMemo, useState } from 'react'
import {
  KeyRound,
  Pencil,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  UserCheck,
  Users as UsersIcon,
  UserX,
} from 'lucide-react'
import { api, fieldErrors, getErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useList } from '../hooks/useList'
import {
  Avatar,
  Badge,
  Card,
  ConfirmDialog,
  EmptyState,
  Field,
  Modal,
  PageHeader,
  Pagination,
  SearchInput,
  Spinner,
  StatCard,
} from '../components/ui'
import { fmtDate } from '../utils/format'

const EMPTY_FORM = {
  username: '',
  first_name: '',
  last_name: '',
  email: '',
  employee_code: '',
  role: '',
  department: '',
  designation: '',
  phone: '',
  date_of_joining: '',
  is_active: true,
  password: '',
}

function UserModal({ open, onClose, user, roles, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState(EMPTY_FORM)
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!open) return
    if (user) {
      setForm({
        username: user.username,
        first_name: user.first_name || '',
        last_name: user.last_name || '',
        email: user.email,
        employee_code: user.employee_code,
        role: user.role || '',
        department: user.department || '',
        designation: user.designation || '',
        phone: user.phone || '',
        date_of_joining: user.date_of_joining || '',
        is_active: user.is_active,
        password: '',
      })
    } else {
      setForm({ ...EMPTY_FORM, role: roles.length ? roles[0].id : '' })
    }
    setErrors({})
  }, [open, user, roles])

  const set = (key, value) => setForm((current) => ({ ...current, [key]: value }))

  const submit = async (event) => {
    event.preventDefault()
    const payload = {
      username: form.username.trim(),
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      email: form.email.trim(),
      employee_code: form.employee_code.trim(),
      role: form.role ? Number(form.role) : null,
      department: form.department.trim(),
      designation: form.designation.trim(),
      phone: form.phone.trim(),
      date_of_joining: form.date_of_joining || null,
      is_active: form.is_active,
    }
    if (form.password) payload.password = form.password
    setSaving(true)
    setErrors({})
    try {
      if (user) {
        await api.patch('/users/' + user.id + '/', payload)
        toast.success('User updated.')
      } else {
        await api.post('/users/', payload)
        toast.success('User account created.')
      }
      onSaved()
      onClose()
    } catch (error) {
      const fields = fieldErrors(error)
      setErrors(Object.keys(fields).length ? fields : { form: getErrorMessage(error) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={user ? 'Edit user' : 'Create user'}
      subtitle={user ? user.full_name + ' · ' + user.employee_code : 'Add a teammate and assign their role.'}
      size="lg"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="user-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null} {user ? 'Save changes' : 'Create user'}
          </button>
        </>
      }
    >
      <form id="user-form" onSubmit={submit} className="form-grid two-col">
        <Field label="First name" required error={errors.first_name}>
          <input value={form.first_name} onChange={(event) => set('first_name', event.target.value)} required />
        </Field>
        <Field label="Last name" error={errors.last_name}>
          <input value={form.last_name} onChange={(event) => set('last_name', event.target.value)} />
        </Field>
        <Field label="Username" required error={errors.username}>
          <input value={form.username} onChange={(event) => set('username', event.target.value)} required autoComplete="off" />
        </Field>
        <Field label="Email" required error={errors.email}>
          <input type="email" value={form.email} onChange={(event) => set('email', event.target.value)} required />
        </Field>
        <Field label="Employee code" error={errors.employee_code} hint="Leave blank to generate automatically.">
          <input value={form.employee_code} onChange={(event) => set('employee_code', event.target.value)} placeholder="EMP0036" />
        </Field>
        <Field label="Role" required error={errors.role}>
          <select value={form.role || ''} onChange={(event) => set('role', event.target.value)} required>
            <option value="">Select a role</option>
            {roles.map((role) => (
              <option key={role.id} value={role.id}>{role.name}</option>
            ))}
          </select>
        </Field>
        <Field label="Department" error={errors.department}>
          <input value={form.department} onChange={(event) => set('department', event.target.value)} placeholder="Engineering" />
        </Field>
        <Field label="Designation" error={errors.designation}>
          <input value={form.designation} onChange={(event) => set('designation', event.target.value)} placeholder="Software Engineer" />
        </Field>
        <Field label="Phone" error={errors.phone}>
          <input value={form.phone} onChange={(event) => set('phone', event.target.value)} placeholder="+91 90000 00000" />
        </Field>
        <Field label="Date of joining" error={errors.date_of_joining}>
          <input type="date" value={form.date_of_joining} onChange={(event) => set('date_of_joining', event.target.value)} />
        </Field>
        <Field label={user ? 'New password' : 'Password'} required={!user} error={errors.password} hint={user ? 'Leave blank to keep the current password.' : 'At least 8 characters.'} className="span-2">
          <input type="password" value={form.password} onChange={(event) => set('password', event.target.value)} required={!user} minLength={8} autoComplete="new-password" />
        </Field>
        <label className="checkbox-row span-2">
          <input type="checkbox" checked={Boolean(form.is_active)} onChange={(event) => set('is_active', event.target.checked)} />
          <span>Account is active and can sign in</span>
        </label>
        {errors.form ? <div className="form-error span-2">{errors.form}</div> : null}
        {errors.detail ? <div className="form-error span-2">{errors.detail}</div> : null}
      </form>
    </Modal>
  )
}

function ResetPasswordModal({ open, onClose, user, onSaved }) {
  const toast = useToast()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) {
      setPassword('')
      setConfirm('')
      setError('')
    }
  }, [open])

  const submit = async (event) => {
    event.preventDefault()
    if (password !== confirm) {
      setError('Passwords do not match.')
      return
    }
    setSaving(true)
    setError('')
    try {
      await api.post('/users/' + user.id + '/set-password/', { new_password: password })
      toast.success('Password reset for ' + user.full_name + '.')
      onSaved()
      onClose()
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Reset password"
      subtitle={user ? user.full_name + ' · ' + user.username : ''}
      size="sm"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="reset-password" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null} Reset password
          </button>
        </>
      }
    >
      <form id="reset-password" onSubmit={submit} className="form-grid">
        <Field label="New password" required hint="At least 8 characters.">
          <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={8} required autoComplete="new-password" />
        </Field>
        <Field label="Confirm password" required>
          <input type="password" value={confirm} onChange={(event) => setConfirm(event.target.value)} minLength={8} required autoComplete="new-password" />
        </Field>
        {error ? <div className="form-error">{error}</div> : null}
      </form>
    </Modal>
  )
}

export default function Users() {
  const { user: currentUser, can } = useAuth()
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  const [page, setPage] = useState(1)
  const [modalOpen, setModalOpen] = useState(false)
  const [editUser, setEditUser] = useState(null)
  const [resetTarget, setResetTarget] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const canManage = can('accounts.add_user') || can('accounts.change_user')
  const roles = useList(canManage ? '/roles/' : null, { page_size: 50, ordering: 'name' })
  const users = useList('/users/', {
    search: search || undefined,
    role: roleFilter || undefined,
    is_active: activeFilter || undefined,
    page,
    page_size: 15,
    ordering: 'first_name',
  })

  const items = users.results || []
  const activeCount = items.filter((item) => item.is_active).length
  const adminCount = items.filter((item) => item.role_name === 'Administrator').length
  const departments = new Set(items.map((item) => item.department).filter(Boolean)).size

  const openCreate = () => {
    setEditUser(null)
    setModalOpen(true)
  }

  const openEdit = (item) => {
    setEditUser(item)
    setModalOpen(true)
  }

  const remove = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await api.delete('/users/' + deleteTarget.id + '/')
      toast.success('User account deleted.')
      setDeleteTarget(null)
      users.reload()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="page-stack">
      <PageHeader title="User management" subtitle="Create accounts, assign roles and keep the employee directory current.">
        {can('accounts.add_user') ? (
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            <Plus size={16} /> Add user
          </button>
        ) : null}
      </PageHeader>

      <div className="stat-grid">
        <StatCard icon={UsersIcon} label="Users in view" value={users.count} hint="Matching the current filters" />
        <StatCard icon={UserCheck} label="Active accounts" value={activeCount} hint="On this page" tone="green" />
        <StatCard icon={ShieldCheck} label="Administrators" value={adminCount} hint="On this page" tone="violet" />
        <StatCard icon={UsersIcon} label="Departments" value={departments} hint="Represented on this page" tone="amber" />
      </div>

      <Card bodyClassName="table-card-body">
        <div className="filter-bar">
          <SearchInput value={search} onChange={(value) => { setSearch(value); setPage(1) }} placeholder="Search name, email or code…" />
          {roles.results.length ? (
            <select value={roleFilter} onChange={(event) => { setRoleFilter(event.target.value); setPage(1) }}>
              <option value="">All roles</option>
              {roles.results.map((role) => (
                <option key={role.id} value={role.id}>{role.name}</option>
              ))}
            </select>
          ) : null}
          <select value={activeFilter} onChange={(event) => { setActiveFilter(event.target.value); setPage(1) }}>
            <option value="">All accounts</option>
            <option value="true">Active</option>
            <option value="false">Inactive</option>
          </select>
          <button type="button" className="icon-btn" onClick={users.reload} aria-label="Refresh"><RefreshCw size={16} /></button>
        </div>

        {users.loading ? (
          <div className="inline-loading"><Spinner size={20} /> Loading users…</div>
        ) : users.error ? (
          <EmptyState title="Could not load users" description={users.error} action={<button className="btn btn-primary" onClick={users.reload}>Retry</button>} />
        ) : items.length ? (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Role</th>
                    <th>Department</th>
                    <th>Email</th>
                    <th>Joined</th>
                    <th>Status</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="person-cell">
                          <Avatar name={item.full_name} size="sm" />
                          <div>
                            <strong>{item.full_name}</strong>
                            <small>{item.employee_code} · @{item.username}</small>
                          </div>
                        </div>
                      </td>
                      <td><Badge tone="indigo">{item.role_name || 'Unassigned'}</Badge></td>
                      <td>
                        <div className="stacked-times">
                          <span>{item.department || '—'}</span>
                          <small className="muted">{item.designation || ''}</small>
                        </div>
                      </td>
                      <td>{item.email}</td>
                      <td>{fmtDate(item.date_of_joining)}</td>
                      <td><Badge status={item.is_active ? 'active' : 'inactive'}>{item.is_active ? 'Active' : 'Inactive'}</Badge></td>
                      <td className="row-actions">
                        {can('accounts.change_user') ? (
                          <>
                            <button type="button" className="icon-btn" onClick={() => openEdit(item)} aria-label="Edit user"><Pencil size={15} /></button>
                            <button type="button" className="icon-btn" onClick={() => setResetTarget(item)} aria-label="Reset password"><KeyRound size={15} /></button>
                          </>
                        ) : null}
                        {can('accounts.delete_user') && currentUser && currentUser.id !== item.id ? (
                          <button type="button" className="icon-btn danger" onClick={() => setDeleteTarget(item)} aria-label="Delete user"><Trash2 size={15} /></button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} count={users.count} pageSize={15} onChange={setPage} />
          </>
        ) : (
          <EmptyState icon={UserX} title="No users match the filters" description="Try a different search or role." />
        )}
      </Card>

      <UserModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        user={editUser}
        roles={roles.results}
        onSaved={users.reload}
      />
      <ResetPasswordModal open={Boolean(resetTarget)} onClose={() => setResetTarget(null)} user={resetTarget} onSaved={() => {}} />
      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete user account"
        message={deleteTarget ? 'Delete ' + deleteTarget.full_name + '? Their attendance, leave and work log records will also be removed. Consider deactivating the account instead.' : ''}
        confirmLabel="Delete user"
        tone="danger"
        loading={deleting}
        onConfirm={remove}
        onClose={() => setDeleteTarget(null)}
      />
    </div>
  )
}
