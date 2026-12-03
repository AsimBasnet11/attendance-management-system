import { useEffect, useState } from 'react'
import { api, fieldErrors, getErrorMessage } from '../api/client'
import { useToast } from '../context/ToastContext'
import { Field, Modal, Spinner } from './ui'

export default function ProjectModal({ open, onClose, project, users, currentUser, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({})
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!open) return
    if (project) {
      setForm({
        code: project.code,
        name: project.name,
        client: project.client || '',
        status: project.status,
        start_date: project.start_date || '',
        end_date: project.end_date || '',
        description: project.description || '',
        manager_id: project.manager ? project.manager.id : '',
      })
    } else {
      setForm({
        code: '',
        name: '',
        client: '',
        status: 'active',
        start_date: '',
        end_date: '',
        description: '',
        manager_id: currentUser ? currentUser.id : '',
      })
    }
    setErrors({})
  }, [open, project, currentUser])

  const set = (key, value) => setForm((current) => ({ ...current, [key]: value }))

  const submit = async (event) => {
    event.preventDefault()
    const payload = {
      code: form.code.trim().toUpperCase(),
      name: form.name.trim(),
      client: form.client.trim(),
      status: form.status,
      start_date: form.start_date || null,
      end_date: form.end_date || null,
      description: form.description,
      manager_id: form.manager_id ? Number(form.manager_id) : null,
    }
    setSaving(true)
    setErrors({})
    try {
      if (project) {
        await api.patch('/projects/' + project.id + '/', payload)
        toast.success('Project updated.')
      } else {
        await api.post('/projects/', payload)
        toast.success('Project created.')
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
      title={project ? 'Edit project' : 'Create project'}
      subtitle="Projects connect assignments and daily work logs."
      size="lg"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="project-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null} {project ? 'Save changes' : 'Create project'}
          </button>
        </>
      }
    >
      <form id="project-form" onSubmit={submit} className="form-grid two-col">
        <Field label="Project code" required error={errors.code} hint="Unique, e.g. PRJ-006.">
          <input value={form.code || ''} onChange={(event) => set('code', event.target.value)} required maxLength={20} placeholder="PRJ-006" />
        </Field>
        <Field label="Status" required error={errors.status}>
          <select value={form.status || 'active'} onChange={(event) => set('status', event.target.value)}>
            <option value="active">Active</option>
            <option value="on_hold">On hold</option>
            <option value="completed">Completed</option>
          </select>
        </Field>
        <Field label="Project name" required error={errors.name} className="span-2">
          <input value={form.name || ''} onChange={(event) => set('name', event.target.value)} required maxLength={150} placeholder="Customer Portal Revamp" />
        </Field>
        <Field label="Client" error={errors.client}>
          <input value={form.client || ''} onChange={(event) => set('client', event.target.value)} placeholder="Client or internal" />
        </Field>
        <Field label="Project manager" error={errors.manager_id}>
          {users.length ? (
            <select value={form.manager_id || ''} onChange={(event) => set('manager_id', event.target.value)}>
              <option value="">Unassigned</option>
              {users.map((user) => (
                <option key={user.id} value={user.id}>{user.full_name} ({user.employee_code})</option>
              ))}
            </select>
          ) : (
            <input value={currentUser ? currentUser.full_name : ''} readOnly />
          )}
        </Field>
        <Field label="Start date" error={errors.start_date}>
          <input type="date" value={form.start_date || ''} onChange={(event) => set('start_date', event.target.value)} />
        </Field>
        <Field label="End date" error={errors.end_date}>
          <input type="date" min={form.start_date || ''} value={form.end_date || ''} onChange={(event) => set('end_date', event.target.value)} />
        </Field>
        <Field label="Description" className="span-2">
          <textarea rows={4} value={form.description || ''} onChange={(event) => set('description', event.target.value)} placeholder="What is this project about?" />
        </Field>
        {errors.form ? <div className="form-error span-2">{errors.form}</div> : null}
        {errors.detail ? <div className="form-error span-2">{errors.detail}</div> : null}
      </form>
    </Modal>
  )
}
