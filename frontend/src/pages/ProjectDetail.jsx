import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  CalendarDays,
  ClipboardList,
  Clock3,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  UserMinus,
  Users,
} from 'lucide-react'
import { api, getErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useGet, useList } from '../hooks/useList'
import {
  Avatar,
  Badge,
  Card,
  ConfirmDialog,
  EmptyState,
  Field,
  InfoGrid,
  Modal,
  PageHeader,
  Spinner,
  StatCard,
} from '../components/ui'
import ProjectModal from '../components/ProjectModal'
import { fmtDate, fmtHours } from '../utils/format'

function AddMemberModal({ open, onClose, project, onSaved }) {
  const toast = useToast()
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(false)
  const [form, setForm] = useState({ user_id: '', project_role: 'Member' })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!open) return
    setLoading(true)
    setError('')
    setForm({ user_id: '', project_role: 'Member' })
    api
      .get('/projects/' + project.id + '/available-users/')
      .then((response) => setUsers(response.data))
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false))
  }, [open, project])

  const submit = async (event) => {
    event.preventDefault()
    if (!form.user_id) {
      setError('Select a user to assign.')
      return
    }
    setSaving(true)
    setError('')
    try {
      await api.post('/projects/' + project.id + '/assign/', {
        user_id: Number(form.user_id),
        project_role: form.project_role || 'Member',
      })
      toast.success('Member assigned to the project.')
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
      title="Assign a team member"
      subtitle={project ? project.name : ''}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="assign-form" className="btn btn-primary" disabled={saving || loading}>
            {saving ? <Spinner size={16} /> : null} Assign member
          </button>
        </>
      }
    >
      <form id="assign-form" onSubmit={submit} className="form-grid">
        <Field label="Employee" required>
          <select value={form.user_id} onChange={(event) => setForm({ ...form, user_id: event.target.value })} disabled={loading}>
            <option value="">{loading ? 'Loading users…' : 'Select an employee'}</option>
            {users.map((user) => (
              <option key={user.id} value={user.id}>{user.full_name} ({user.employee_code}) · {user.department || 'No department'}</option>
            ))}
          </select>
        </Field>
        <Field label="Role on project" hint="For example Developer, QA, Designer or Analyst.">
          <input value={form.project_role} onChange={(event) => setForm({ ...form, project_role: event.target.value })} placeholder="Member" />
        </Field>
        {users.length === 0 && !loading ? <div className="inline-note">All active users are already assigned to this project.</div> : null}
        {error ? <div className="form-error">{error}</div> : null}
      </form>
    </Modal>
  )
}

export default function ProjectDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user, can } = useAuth()
  const toast = useToast()
  const [editOpen, setEditOpen] = useState(false)
  const [assignOpen, setAssignOpen] = useState(false)
  const [unassignTarget, setUnassignTarget] = useState(null)
  const [unassigning, setUnassigning] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deleting, setDeleting] = useState(false)

  const canEdit = can('projects.change_project')
  const canDelete = can('projects.delete_project')
  const canAssign = can('projects.assign_project')
  const canViewUsers = can('accounts.view_user')
  const canSeeAllLogs = can('worklogs.view_all_worklogs')

  const projectState = useGet('/projects/' + id + '/')
  const users = useList(canViewUsers ? '/users/' : null, { page_size: 100, is_active: true, ordering: 'first_name' })
  const worklogs = useList('/worklogs/', { project: id, page_size: 50, ordering: '-date' })

  const project = projectState.data
  const members = project ? project.assignments || [] : []
  const logItems = worklogs.results || []
  const totalHours = useMemo(() => logItems.reduce((total, item) => total + Number(item.hours), 0), [logItems])

  const unassign = async () => {
    if (!unassignTarget) return
    setUnassigning(true)
    try {
      await api.post('/projects/' + id + '/unassign/', { user_id: unassignTarget.user.id })
      toast.success('Member removed from the project.')
      setUnassignTarget(null)
      projectState.reload()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setUnassigning(false)
    }
  }

  const removeProject = async () => {
    setDeleting(true)
    try {
      await api.delete('/projects/' + id + '/')
      toast.success('Project deleted.')
      navigate('/projects')
    } catch (error) {
      toast.error(getErrorMessage(error))
      setDeleteOpen(false)
    } finally {
      setDeleting(false)
    }
  }

  if (projectState.loading && !project) {
    return <div className="page-loading"><Spinner size={26} /><span>Loading project…</span></div>
  }

  if (projectState.error || !project) {
    return (
      <Card>
        <EmptyState
          title="Project not available"
          description={projectState.error || 'This project may not exist or you are not assigned to it.'}
          action={<Link to="/projects" className="btn btn-primary">Back to projects</Link>}
        />
      </Card>
    )
  }

  return (
    <div className="page-stack">
      <Link to="/projects" className="back-link"><ArrowLeft size={16} /> All projects</Link>

      <PageHeader
        title={project.name}
        subtitle={project.code + (project.client ? ' · ' + project.client : '')}
      >
        <Badge status={project.status} />
        {canEdit ? (
          <button type="button" className="btn btn-secondary" onClick={() => setEditOpen(true)}>
            <Pencil size={16} /> Edit
          </button>
        ) : null}
        {canDelete ? (
          <button type="button" className="btn btn-ghost danger-text" onClick={() => setDeleteOpen(true)}>
            <Trash2 size={16} /> Delete
          </button>
        ) : null}
      </PageHeader>

      <div className="stat-grid">
        <StatCard icon={Users} label="Team members" value={project.member_count} hint="Actively assigned" />
        <StatCard icon={ClipboardList} label="Work log entries" value={worklogs.count} hint="Recorded against this project" tone="violet" />
        <StatCard icon={Clock3} label="Hours in view" value={fmtHours(totalHours)} hint="Latest entries" tone="green" />
        <StatCard icon={CalendarDays} label="Timeline" value={project.end_date ? fmtDate(project.end_date) : 'Open'} hint={project.start_date ? 'Started ' + fmtDate(project.start_date) : 'No start date'} tone="amber" />
      </div>

      <div className="detail-grid">
        <Card title="Project overview" subtitle="Key ownership and delivery details.">
          <p className="project-description">{project.description || 'No description has been added for this project.'}</p>
          <InfoGrid
            items={[
              { label: 'Project code', value: project.code },
              { label: 'Client', value: project.client || 'Internal' },
              { label: 'Manager', value: project.manager ? project.manager.full_name : 'Unassigned' },
              { label: 'Status', value: project.status_display },
              { label: 'Start date', value: fmtDate(project.start_date) },
              { label: 'End date', value: fmtDate(project.end_date) },
              { label: 'Created by', value: project.created_by ? project.created_by.full_name : '—' },
              { label: 'Created on', value: fmtDate(project.created_at) },
            ]}
          />
        </Card>

        <Card
          title="Team members"
          subtitle="Only active assignments can log work against this project."
          actions={
            canAssign ? (
              <button type="button" className="btn btn-sm btn-secondary" onClick={() => setAssignOpen(true)}>
                <Plus size={15} /> Assign
              </button>
            ) : null
          }
          bodyClassName="table-card-body"
        >
          {members.length ? (
            <div className="member-list">
              {members.map((assignment) => (
                <div key={assignment.id} className="member-row">
                  <Avatar name={assignment.user.full_name} size="sm" />
                  <div className="member-main">
                    <strong>{assignment.user.full_name}</strong>
                    <small>{assignment.user.employee_code} · {assignment.project_role}</small>
                  </div>
                  <span className="muted small">{fmtDate(assignment.assigned_on)}</span>
                  {canAssign ? (
                    <button type="button" className="icon-btn danger" onClick={() => setUnassignTarget(assignment)} aria-label="Remove member">
                      <UserMinus size={16} />
                    </button>
                  ) : null}
                </div>
              ))}
            </div>
          ) : (
            <EmptyState icon={Users} title="No team members" description={canAssign ? 'Assign employees so they can log work against this project.' : 'No one is currently assigned.'} />
          )}
        </Card>
      </div>

      <Card
        title="Project work logs"
        subtitle={canSeeAllLogs ? 'All team work recorded against this project.' : 'Your work recorded against this project.'}
        actions={<button type="button" className="icon-btn" onClick={worklogs.reload} aria-label="Refresh"><RefreshCw size={16} /></button>}
        bodyClassName="table-card-body"
      >
        {worklogs.loading ? (
          <div className="inline-loading"><Spinner size={20} /> Loading work logs…</div>
        ) : logItems.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {canSeeAllLogs ? <th>Employee</th> : null}
                  <th>Date</th>
                  <th>Hours</th>
                  <th>Description</th>
                </tr>
              </thead>
              <tbody>
                {logItems.map((item) => (
                  <tr key={item.id}>
                    {canSeeAllLogs ? (
                      <td>
                        <div className="person-cell">
                          <Avatar name={item.user.full_name} size="sm" />
                          <div>
                            <strong>{item.user.full_name}</strong>
                            <small>{item.user.employee_code}</small>
                          </div>
                        </div>
                      </td>
                    ) : null}
                    <td>{fmtDate(item.date)}</td>
                    <td className="strong-cell">{Number(item.hours)}h</td>
                    <td><span className="truncate-cell wide" title={item.description}>{item.description}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState icon={ClipboardList} title="No work logs yet" description="Daily work logs recorded against this project will appear here." />
        )}
      </Card>

      <ProjectModal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        project={project}
        users={users.results}
        currentUser={user}
        onSaved={projectState.reload}
      />

      <AddMemberModal
        open={assignOpen}
        onClose={() => setAssignOpen(false)}
        project={project}
        onSaved={projectState.reload}
      />

      <ConfirmDialog
        open={Boolean(unassignTarget)}
        title="Remove project member"
        message={unassignTarget ? 'Remove ' + unassignTarget.user.full_name + ' from this project? Their historical work logs will be preserved.' : ''}
        confirmLabel="Remove member"
        tone="danger"
        loading={unassigning}
        onConfirm={unassign}
        onClose={() => setUnassignTarget(null)}
      />

      <ConfirmDialog
        open={deleteOpen}
        title="Delete project"
        message={'Delete "' + project.name + '"? This is only possible when no work logs exist for the project.'}
        confirmLabel="Delete project"
        tone="danger"
        loading={deleting}
        onConfirm={removeProject}
        onClose={() => setDeleteOpen(false)}
      />
    </div>
  )
}
