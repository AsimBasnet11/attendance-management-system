import { useEffect, useMemo, useState } from 'react'
import {
  ClipboardList,
  Clock3,
  FolderKanban,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react'
import { api, fieldErrors, getErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useList } from '../hooks/useList'
import {
  Avatar,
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
  Tabs,
} from '../components/ui'
import { fmtDate, fmtWeekday, monthInput, monthLabel, todayInput } from '../utils/format'

function WorkLogModal({ open, onClose, record, projects, users, canManage, currentUser, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({})
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!open) return
    if (record) {
      setForm({
        user_id: record.user.id,
        user_name: record.user.full_name,
        project_id: record.project.id,
        date: record.date,
        hours: record.hours,
        description: record.description,
      })
    } else {
      setForm({
        user_id: currentUser ? currentUser.id : '',
        project_id: projects.length ? projects[0].id : '',
        date: todayInput(),
        hours: '8',
        description: '',
      })
    }
    setErrors({})
  }, [open, record, projects, currentUser])

  const submit = async (event) => {
    event.preventDefault()
    const payload = {
      project_id: Number(form.project_id),
      date: form.date,
      hours: String(form.hours),
      description: form.description,
    }
    if (!record && canManage && form.user_id) payload.user_id = Number(form.user_id)
    setSaving(true)
    setErrors({})
    try {
      if (record) {
        await api.patch('/worklogs/' + record.id + '/', payload)
        toast.success('Work log updated.')
      } else {
        await api.post('/worklogs/', payload)
        toast.success('Work log recorded.')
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
      title={record ? 'Edit work log' : 'Add work log'}
      subtitle={record ? record.user.full_name + ' · ' + fmtDate(record.date) : 'Record the work completed against a project.'}
      size="lg"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="worklog-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null} {record ? 'Save changes' : 'Save work log'}
          </button>
        </>
      }
    >
      <form id="worklog-form" onSubmit={submit} className="form-grid two-col">
        {!record && canManage ? (
          <Field label="Employee" className="span-2" hint="Leave as yourself or log on behalf of a team member.">
            <select value={form.user_id} onChange={(event) => setForm({ ...form, user_id: event.target.value })}>
              {users.map((user) => (
                <option key={user.id} value={user.id}>{user.full_name} ({user.employee_code})</option>
              ))}
            </select>
          </Field>
        ) : null}
        {record ? (
          <div className="field span-2">
            <label>Employee</label>
            <div className="readonly-value">{form.user_name}</div>
          </div>
        ) : null}
        <Field label="Project" required error={errors.project_id}>
          <select value={form.project_id} onChange={(event) => setForm({ ...form, project_id: event.target.value })} required>
            <option value="">Select a project</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>{project.code} · {project.name}</option>
            ))}
          </select>
        </Field>
        <Field label="Date" required error={errors.date}>
          <input type="date" max={todayInput()} value={form.date || ''} onChange={(event) => setForm({ ...form, date: event.target.value })} required />
        </Field>
        <Field label="Hours" required error={errors.hours} hint="Between 0.25 and 24 hours.">
          <input type="number" min="0.25" max="24" step="0.25" value={form.hours || ''} onChange={(event) => setForm({ ...form, hours: event.target.value })} required />
        </Field>
        <div className="field">
          <label>Total logged for the day</label>
          <div className="readonly-value">The API prevents more than 24 hours per employee per day.</div>
        </div>
        <Field label="Work description" required error={errors.description} className="span-2" hint="At least 10 characters. Describe the completed tasks.">
          <textarea
            rows={4}
            minLength={10}
            required
            value={form.description || ''}
            onChange={(event) => setForm({ ...form, description: event.target.value })}
            placeholder="e.g. Implemented the attendance summary endpoint and added API tests."
          />
        </Field>
        {errors.form ? <div className="form-error span-2">{errors.form}</div> : null}
        {errors.detail ? <div className="form-error span-2">{errors.detail}</div> : null}
      </form>
    </Modal>
  )
}

export default function WorkLogs() {
  const { user, can } = useAuth()
  const toast = useToast()
  const canTeam = can('worklogs.view_all_worklogs')
  const canManage = can('worklogs.manage_worklogs')
  const [tab, setTab] = useState('mine')
  const [month, setMonth] = useState(monthInput())
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [userFilter, setUserFilter] = useState('')
  const [projectFilter, setProjectFilter] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [editRecord, setEditRecord] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const myLogs = useList('/worklogs/', { month, page_size: 100, ordering: '-date' })
  const teamLogs = useList(canTeam ? '/worklogs/' : null, {
    month,
    user: userFilter || undefined,
    project: projectFilter || undefined,
    search: search || undefined,
    page,
    page_size: 20,
    ordering: '-date',
  })
  const projects = useList('/projects/', { page_size: 100, ordering: 'name' })
  const users = useList(canManage ? '/users/' : null, { page_size: 100, is_active: true, ordering: 'first_name' })

  const mySummary = useMemo(() => {
    const items = myLogs.results || []
    return {
      hours: items.reduce((total, item) => total + Number(item.hours), 0),
      entries: items.length,
      projects: new Set(items.map((item) => item.project.id)).size,
    }
  }, [myLogs.results])

  const teamHours = (teamLogs.results || []).reduce((total, item) => total + Number(item.hours), 0)

  const openCreate = () => {
    setEditRecord(null)
    setModalOpen(true)
  }

  const openEdit = (record) => {
    setEditRecord(record)
    setModalOpen(true)
  }

  const refresh = () => {
    myLogs.reload()
    if (canTeam) teamLogs.reload()
  }

  const remove = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await api.delete('/worklogs/' + deleteTarget.id + '/')
      toast.success('Work log deleted.')
      setDeleteTarget(null)
      refresh()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setDeleting(false)
    }
  }

  const canModify = (record) => record.user.id === (user ? user.id : -1) || canManage

  return (
    <div className="page-stack">
      <PageHeader title="Work logs" subtitle="Daily records of completed tasks, linked to the right project and employee.">
        {can('worklogs.add_worklog') ? (
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            <Plus size={16} /> Add work log
          </button>
        ) : null}
      </PageHeader>

      {canTeam ? <Tabs tabs={[{ id: 'mine', label: 'My work logs' }, { id: 'team', label: 'Team work logs' }]} active={tab} onChange={setTab} /> : null}

      {tab === 'mine' ? (
        <div className="page-stack">
          <div className="stat-grid">
            <StatCard icon={Clock3} label="Hours logged" value={mySummary.hours.toFixed(1)} hint={monthLabel(month)} />
            <StatCard icon={ClipboardList} label="Entries" value={mySummary.entries} hint="Across the selected month" tone="violet" />
            <StatCard icon={FolderKanban} label="Projects covered" value={mySummary.projects} hint="Distinct projects" tone="green" />
            <StatCard icon={Clock3} label="Average per entry" value={mySummary.entries ? (mySummary.hours / mySummary.entries).toFixed(1) + 'h' : '0h'} hint="Logged time" tone="amber" />
          </div>

          <Card
            title="My daily work logs"
            subtitle="Edit or remove your own entries while the project is active."
            actions={
              <div className="inline-controls">
                <input type="month" aria-label="Month" value={month} onChange={(event) => setMonth(event.target.value)} />
                <button type="button" className="icon-btn" onClick={myLogs.reload} aria-label="Refresh"><RefreshCw size={16} /></button>
              </div>
            }
            bodyClassName="table-card-body"
          >
            {myLogs.loading ? (
              <div className="inline-loading"><Spinner size={20} /> Loading work logs…</div>
            ) : myLogs.results.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Project</th>
                      <th>Hours</th>
                      <th>Description</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {myLogs.results.map((item) => (
                      <tr key={item.id}>
                        <td>
                          <div className="date-cell">
                            <strong>{fmtDate(item.date)}</strong>
                            <small>{fmtWeekday(item.date)}</small>
                          </div>
                        </td>
                        <td>
                          <div className="project-cell">
                            <span className="project-code">{item.project.code}</span>
                            <span>{item.project.name}</span>
                          </div>
                        </td>
                        <td className="strong-cell">{Number(item.hours)}h</td>
                        <td><span className="truncate-cell wide" title={item.description}>{item.description}</span></td>
                        <td className="row-actions">
                          <button type="button" className="icon-btn" onClick={() => openEdit(item)} aria-label="Edit work log"><Pencil size={15} /></button>
                          <button type="button" className="icon-btn danger" onClick={() => setDeleteTarget(item)} aria-label="Delete work log"><Trash2 size={15} /></button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState
                icon={ClipboardList}
                title="No work logs this month"
                description="Record what you completed each day so project progress and effort stay visible."
                action={can('worklogs.add_worklog') ? <button className="btn btn-primary" onClick={openCreate}>Add your first log</button> : null}
              />
            )}
          </Card>
        </div>
      ) : null}

      {tab === 'team' && canTeam ? (
        <Card
          title="Team work logs"
          subtitle="Review effort across employees and projects. Managers can correct any entry."
          actions={<button type="button" className="icon-btn" onClick={teamLogs.reload} aria-label="Refresh"><RefreshCw size={16} /></button>}
          bodyClassName="table-card-body"
        >
          <div className="filter-bar">
            <input type="month" aria-label="Month" value={month} onChange={(event) => { setMonth(event.target.value); setPage(1) }} />
            <select value={userFilter} onChange={(event) => { setUserFilter(event.target.value); setPage(1) }}>
              <option value="">All employees</option>
              {users.results.map((item) => (
                <option key={item.id} value={item.id}>{item.full_name}</option>
              ))}
            </select>
            <select value={projectFilter} onChange={(event) => { setProjectFilter(event.target.value); setPage(1) }}>
              <option value="">All projects</option>
              {projects.results.map((project) => (
                <option key={project.id} value={project.id}>{project.code} · {project.name}</option>
              ))}
            </select>
            <SearchInput value={search} onChange={(value) => { setSearch(value); setPage(1) }} placeholder="Search descriptions…" />
          </div>

          <div className="filter-summary">
            <span><strong>{teamLogs.count}</strong> entries</span>
            <span><strong>{teamHours.toFixed(1)}h</strong> logged on this page</span>
          </div>

          {teamLogs.loading ? (
            <div className="inline-loading"><Spinner size={20} /> Loading team logs…</div>
          ) : teamLogs.results.length ? (
            <>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Employee</th>
                      <th>Date</th>
                      <th>Project</th>
                      <th>Hours</th>
                      <th>Description</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {teamLogs.results.map((item) => (
                      <tr key={item.id}>
                        <td>
                          <div className="person-cell">
                            <Avatar name={item.user.full_name} size="sm" />
                            <div>
                              <strong>{item.user.full_name}</strong>
                              <small>{item.user.employee_code}</small>
                            </div>
                          </div>
                        </td>
                        <td>{fmtDate(item.date)}</td>
                        <td>
                          <div className="project-cell">
                            <span className="project-code">{item.project.code}</span>
                            <span>{item.project.name}</span>
                          </div>
                        </td>
                        <td className="strong-cell">{Number(item.hours)}h</td>
                        <td><span className="truncate-cell wide" title={item.description}>{item.description}</span></td>
                        <td className="row-actions">
                          {canModify(item) ? (
                            <>
                              <button type="button" className="icon-btn" onClick={() => openEdit(item)} aria-label="Edit work log"><Pencil size={15} /></button>
                              <button type="button" className="icon-btn danger" onClick={() => setDeleteTarget(item)} aria-label="Delete work log"><Trash2 size={15} /></button>
                            </>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={page} count={teamLogs.count} pageSize={20} onChange={setPage} />
            </>
          ) : (
            <EmptyState icon={ClipboardList} title="No work logs match the filters" description="Try another month, employee or project." />
          )}
        </Card>
      ) : null}

      <WorkLogModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        record={editRecord}
        projects={projects.results}
        users={users.results}
        canManage={canManage}
        currentUser={user}
        onSaved={refresh}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete work log"
        message="This work log entry will be permanently removed. This action cannot be undone."
        confirmLabel="Delete entry"
        tone="danger"
        loading={deleting}
        onConfirm={remove}
        onClose={() => setDeleteTarget(null)}
      />
    </div>
  )
}
