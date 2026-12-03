import { useEffect, useMemo, useState } from 'react'
import { Pencil, Plus, RefreshCw, ShieldCheck, Trash2, Users } from 'lucide-react'
import { api, fieldErrors, getErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useGet, useList } from '../hooks/useList'
import {
  Badge,
  Card,
  ConfirmDialog,
  EmptyState,
  Field,
  Modal,
  PageHeader,
  Spinner,
} from '../components/ui'

function RoleModal({ open, onClose, role, groups, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({ name: '', slug: '', description: '', permissions: [] })
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  const codeToId = useMemo(() => {
    const map = {}
    groups.forEach((group) => group.permissions.forEach((permission) => (map[permission.codename] = permission.id)))
    return map
  }, [groups])

  useEffect(() => {
    if (!open) return
    if (role) {
      setForm({
        name: role.name,
        slug: role.slug,
        description: role.description || '',
        permissions: (role.permissions || []).map((code) => codeToId[code]).filter(Boolean),
      })
    } else {
      setForm({ name: '', slug: '', description: '', permissions: [] })
    }
    setErrors({})
  }, [open, role, codeToId])

  const set = (key, value) => setForm((current) => ({ ...current, [key]: value }))

  const toggle = (id) => {
    setForm((current) => ({
      ...current,
      permissions: current.permissions.includes(id)
        ? current.permissions.filter((value) => value !== id)
        : [...current.permissions, id],
    }))
  }

  const toggleGroup = (group) => {
    const ids = group.permissions.map((permission) => permission.id)
    const allSelected = ids.every((id) => form.permissions.includes(id))
    setForm((current) => ({
      ...current,
      permissions: allSelected
        ? current.permissions.filter((id) => !ids.includes(id))
        : Array.from(new Set([...current.permissions, ...ids])),
    }))
  }

  const submit = async (event) => {
    event.preventDefault()
    const slug = form.slug || form.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
    const payload = {
      name: form.name.trim(),
      slug,
      description: form.description.trim(),
      permission_ids: form.permissions,
    }
    setSaving(true)
    setErrors({})
    try {
      if (role) {
        await api.patch('/roles/' + role.id + '/', payload)
        toast.success('Role permissions updated.')
      } else {
        await api.post('/roles/', payload)
        toast.success('Role created.')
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
      title={role ? 'Edit role' : 'Create role'}
      subtitle="Select the modules and actions this role may use."
      size="xl"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="role-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null} {role ? 'Save permissions' : 'Create role'}
          </button>
        </>
      }
    >
      <form id="role-form" onSubmit={submit} className="form-grid">
        <div className="form-grid two-col">
          <Field label="Role name" required error={errors.name}>
            <input value={form.name} onChange={(event) => set('name', event.target.value)} required placeholder="Team Lead" />
          </Field>
          <Field label="Slug" error={errors.slug} hint="Used internally. Auto-generated when left blank.">
            <input value={form.slug} onChange={(event) => set('slug', event.target.value)} placeholder="team-lead" disabled={Boolean(role && role.is_system)} />
          </Field>
        </div>
        <Field label="Description" error={errors.description}>
          <textarea rows={2} value={form.description} onChange={(event) => set('description', event.target.value)} placeholder="What is this role responsible for?" />
        </Field>

        <div className="permission-summary">
          <ShieldCheck size={16} />
          <span><strong>{form.permissions.length}</strong> permissions selected</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setForm({ ...form, permissions: [] })}>Clear all</button>
        </div>

        <div className="permission-groups">
          {groups.map((group) => {
            const ids = group.permissions.map((permission) => permission.id)
            const allSelected = ids.length > 0 && ids.every((id) => form.permissions.includes(id))
            return (
              <div key={group.app} className="permission-group">
                <div className="permission-group-head">
                  <div>
                    <strong>{group.label}</strong>
                    <small>{group.permissions.length} permissions</small>
                  </div>
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => toggleGroup(group)}>
                    {allSelected ? 'Clear group' : 'Select all'}
                  </button>
                </div>
                <div className="permission-list">
                  {group.permissions.map((permission) => (
                    <label key={permission.id} className="permission-item">
                      <input
                        type="checkbox"
                        checked={form.permissions.includes(permission.id)}
                        onChange={() => toggle(permission.id)}
                      />
                      <span>
                        <strong>{permission.name}</strong>
                        <small>{permission.codename}</small>
                      </span>
                    </label>
                  ))}
                </div>
              </div>
            )
          })}
        </div>
        {errors.form ? <div className="form-error">{errors.form}</div> : null}
        {errors.detail ? <div className="form-error">{errors.detail}</div> : null}
      </form>
    </Modal>
  )
}

export default function Roles() {
  const { refreshUser } = useAuth()
  const toast = useToast()
  const [modalOpen, setModalOpen] = useState(false)
  const [editRole, setEditRole] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const roles = useList('/roles/', { page_size: 50, ordering: 'name' })
  const permissions = useGet('/permissions/')
  const groups = permissions.data ? permissions.data.results : []

  const openCreate = () => {
    setEditRole(null)
    setModalOpen(true)
  }

  const openEdit = (role) => {
    setEditRole(role)
    setModalOpen(true)
  }

  const saved = async () => {
    roles.reload()
    await refreshUser()
  }

  const remove = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await api.delete('/roles/' + deleteTarget.id + '/')
      toast.success('Role deleted.')
      setDeleteTarget(null)
      roles.reload()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="page-stack">
      <PageHeader title="Roles & permissions" subtitle="Control exactly which modules and actions each role can access.">
        <button type="button" className="btn btn-primary" onClick={openCreate}>
          <Plus size={16} /> New role
        </button>
      </PageHeader>

      <div className="inline-note">
        <ShieldCheck size={17} />
        <span>Permission changes apply immediately. The four system roles ship with defaults; the Administrator role always receives every permission.</span>
      </div>

      {roles.loading || permissions.loading ? (
        <div className="page-loading"><Spinner size={24} /><span>Loading roles…</span></div>
      ) : roles.error ? (
        <Card>
          <EmptyState title="Could not load roles" description={roles.error} action={<button className="btn btn-primary" onClick={roles.reload}>Retry</button>} />
        </Card>
      ) : (
        <div className="role-grid">
          {roles.results.map((role) => (
            <article key={role.id} className="role-card">
              <div className="role-card-head">
                <span className="role-icon"><ShieldCheck size={20} /></span>
                <div>
                  <h2>{role.name}</h2>
                  <small>{role.slug}</small>
                </div>
                {role.is_system ? <Badge tone="gray">System</Badge> : <Badge tone="green">Custom</Badge>}
              </div>
              <p>{role.description || 'No description provided.'}</p>
              <div className="role-meta">
                <span><Users size={15} /> {role.users_count} user{role.users_count === 1 ? '' : 's'}</span>
                <span><ShieldCheck size={15} /> {role.permissions.length} permissions</span>
              </div>
              <div className="role-card-foot">
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => openEdit(role)}>
                  <Pencil size={15} /> Edit permissions
                </button>
                {!role.is_system ? (
                  <button type="button" className="icon-btn danger" onClick={() => setDeleteTarget(role)} aria-label="Delete role">
                    <Trash2 size={16} />
                  </button>
                ) : null}
              </div>
            </article>
          ))}
        </div>
      )}

      <Card
        title="Permission model"
        subtitle="Permissions are enforced by the API on every request, not only hidden in the interface."
        actions={<button type="button" className="icon-btn" onClick={() => { roles.reload(); permissions.reload() }} aria-label="Refresh"><RefreshCw size={16} /></button>}
      >
        <div className="module-grid">
          {groups.map((group) => (
            <div key={group.app} className="module-chip">
              <strong>{group.label}</strong>
              <span>{group.permissions.length} permissions</span>
            </div>
          ))}
        </div>
      </Card>

      <RoleModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        role={editRole}
        groups={groups}
        onSaved={saved}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete role"
        message={deleteTarget ? 'Delete the "' + deleteTarget.name + '" role? Roles assigned to users cannot be deleted.' : ''}
        confirmLabel="Delete role"
        tone="danger"
        loading={deleting}
        onConfirm={remove}
        onClose={() => setDeleteTarget(null)}
      />
    </div>
  )
}
