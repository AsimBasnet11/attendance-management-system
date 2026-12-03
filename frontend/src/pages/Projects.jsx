import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  CalendarDays,
  FolderKanban,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
  Users,
} from 'lucide-react'
import { api, getErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useList } from '../hooks/useList'
import {
  Avatar,
  Badge,
  Card,
  ConfirmDialog,
  EmptyState,
  PageHeader,
  Pagination,
  SearchInput,
  Spinner,
  StatCard,
} from '../components/ui'
import ProjectModal from '../components/ProjectModal'
import { fmtDate } from '../utils/format'

const STATUS_OPTIONS = [
  { value: '', label: 'All projects' },
  { value: 'active', label: 'Active' },
  { value: 'on_hold', label: 'On hold' },
  { value: 'completed', label: 'Completed' },
]

export default function Projects() {
  const { user, can } = useAuth()
  const toast = useToast()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [modalOpen, setModalOpen] = useState(false)
  const [editProject, setEditProject] = useState(null)
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const canCreate = can('projects.add_project')
  const canEdit = can('projects.change_project')
  const canDelete = can('projects.delete_project')
  const canAssign = can('projects.assign_project')
  const canViewUsers = can('accounts.view_user')

  const projects = useList('/projects/', {
    search: search || undefined,
    status: status || undefined,
    page,
    page_size: 12,
    ordering: '-created_at',
  })
  const users = useList(canViewUsers ? '/users/' : null, { page_size: 100, is_active: true, ordering: 'first_name' })

  const items = projects.results || []
  const active = items.filter((item) => item.status === 'active').length
  const completed = items.filter((item) => item.status === 'completed').length
  const members = new Set()
  items.forEach((project) => (project.assignments || []).forEach((assignment) => members.add(assignment.user.id)))

  const openCreate = () => {
    setEditProject(null)
    setModalOpen(true)
  }

  const openEdit = (project) => {
    setEditProject(project)
    setModalOpen(true)
  }

  const remove = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await api.delete('/projects/' + deleteTarget.id + '/')
      toast.success('Project deleted.')
      setDeleteTarget(null)
      projects.reload()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="page-stack">
      <PageHeader title="Projects" subtitle="Create projects, assign team members and track project-wise work logs.">
        {canCreate ? (
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            <Plus size={16} /> New project
          </button>
        ) : null}
      </PageHeader>

      <div className="stat-grid">
        <StatCard icon={FolderKanban} label="Projects in view" value={projects.count} hint="Matching the current filters" />
        <StatCard icon={FolderKanban} label="Active" value={active} hint="On this page" tone="green" />
        <StatCard icon={FolderKanban} label="Completed" value={completed} hint="On this page" tone="blue" />
        <StatCard icon={Users} label="Unique members" value={members.size} hint="Across visible projects" tone="violet" />
      </div>

      <Card bodyClassName="projects-card-body">
        <div className="filter-bar">
          <SearchInput value={search} onChange={(value) => { setSearch(value); setPage(1) }} placeholder="Search project, client or code…" />
          <select value={status} onChange={(event) => { setStatus(event.target.value); setPage(1) }}>
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
          <button type="button" className="icon-btn" onClick={projects.reload} aria-label="Refresh"><RefreshCw size={16} /></button>
        </div>

        {projects.loading ? (
          <div className="inline-loading"><Spinner size={22} /> Loading projects…</div>
        ) : projects.error ? (
          <EmptyState title="Could not load projects" description={projects.error} action={<button className="btn btn-primary" onClick={projects.reload}>Retry</button>} />
        ) : items.length ? (
          <>
            <div className="project-grid">
              {items.map((project) => (
                <article key={project.id} className="project-card">
                  <div className="project-card-top">
                    <span className="project-code">{project.code}</span>
                    <Badge status={project.status} />
                  </div>
                  <Link to={'/projects/' + project.id} className="project-card-title">{project.name}</Link>
                  <p className="project-card-client">{project.client || 'Internal project'}</p>
                  <div className="project-card-meta">
                    <span><CalendarDays size={14} /> {fmtDate(project.start_date)}{project.end_date ? ' – ' + fmtDate(project.end_date) : ''}</span>
                    <span><Users size={14} /> {project.manager ? project.manager.full_name : 'No manager'}</span>
                  </div>
                  <div className="project-card-foot">
                    <div className="avatar-stack">
                      {(project.assignments || []).slice(0, 4).map((assignment) => (
                        <Avatar key={assignment.id} name={assignment.user.full_name} size="xs" />
                      ))}
                      {(project.member_count || 0) > 4 ? <span className="avatar-more">+{project.member_count - 4}</span> : null}
                      {project.member_count === 0 ? <span className="muted small">No members yet</span> : null}
                    </div>
                    <div className="card-row-actions">
                      {canAssign ? (
                        <Link to={'/projects/' + project.id} className="btn btn-sm btn-ghost">Members</Link>
                      ) : null}
                      {canEdit ? (
                        <button type="button" className="icon-btn" onClick={() => openEdit(project)} aria-label="Edit project"><Pencil size={15} /></button>
                      ) : null}
                      {canDelete ? (
                        <button type="button" className="icon-btn danger" onClick={() => setDeleteTarget(project)} aria-label="Delete project"><Trash2 size={15} /></button>
                      ) : null}
                    </div>
                  </div>
                </article>
              ))}
            </div>
            <Pagination page={page} count={projects.count} pageSize={12} onChange={setPage} />
          </>
        ) : (
          <EmptyState
            icon={FolderKanban}
            title="No projects found"
            description={canCreate ? 'Create your first project to start assigning work.' : 'A project manager will assign you to a project when work is ready.'}
            action={canCreate ? <button className="btn btn-primary" onClick={openCreate}>Create project</button> : null}
          />
        )}
      </Card>

      <ProjectModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        project={editProject}
        users={users.results}
        currentUser={user}
        onSaved={projects.reload}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete project"
        message={deleteTarget ? 'Delete "' + deleteTarget.name + '"? Projects with work logs cannot be deleted; archive them by marking them completed instead.' : ''}
        confirmLabel="Delete project"
        tone="danger"
        loading={deleting}
        onConfirm={remove}
        onClose={() => setDeleteTarget(null)}
      />
    </div>
  )
}
