import { Link } from 'react-router-dom'
import {
  ArrowRight,
  CalendarCheck2,
  CalendarDays,
  ClipboardList,
  Clock3,
  Coffee,
  FileCheck2,
  FolderKanban,
  LogIn,
  ShieldCheck,
  Timer,
  UserCheck,
  Users,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useGet, useList } from '../hooks/useList'
import { Badge, Card, EmptyState, PageHeader, Spinner, StatCard } from '../components/ui'
import { fmtDate, fmtMinutes, fmtTime, statusLabel } from '../utils/format'

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

export default function Dashboard() {
  const { user, can, canAny } = useAuth()
  const summary = useGet('/dashboard/summary/')
  const projects = useList('/projects/', { page_size: 5, ordering: '-created_at' })

  if (summary.loading && !summary.data) {
    return (
      <div className="page-loading">
        <Spinner size={26} />
        <span>Loading dashboard…</span>
      </div>
    )
  }

  if (summary.error) {
    return (
      <Card>
        <EmptyState
          title="Could not load the dashboard"
          description={summary.error}
          action={<button className="btn btn-primary" onClick={summary.reload}>Try again</button>}
        />
      </Card>
    )
  }

  const data = summary.data || {}
  const attendance = data.my_attendance_today
  const month = data.my_month || {}
  const leave = data.my_leave_balance
  const pendingTotal = (data.my_pending_corrections || 0) + (data.my_pending_leaves || 0)
  const canApprove = can('attendance.review_correction') || can('leaves.approve_leave')
  const approvalCount = (data.pending_corrections || 0) + (data.pending_leaves || 0)
  const firstProjectList = projects.results || []

  return (
    <div className="page-stack">
      <PageHeader
        title={greeting() + ', ' + (user ? user.first_name || user.full_name : '')}
        subtitle="Here is what is happening across your workspace today."
      >
        {can('attendance.view_attendance') ? (
          <Link to="/attendance" className="btn btn-primary">
            <LogIn size={17} /> Open attendance
          </Link>
        ) : null}
      </PageHeader>

      <div className="stat-grid">
        <StatCard
          icon={Clock3}
          label="Work hours this month"
          value={fmtMinutes(month.work_minutes)}
          hint={(month.present_days || 0) + ' attendance days recorded'}
        />
        <StatCard
          icon={CalendarCheck2}
          label="Present days"
          value={month.present_days || 0}
          hint={fmtMinutes(month.break_minutes) + ' on breaks'}
          tone="green"
        />
        <StatCard
          icon={CalendarDays}
          label="Leave available"
          value={leave ? leave.full_available + ' full · ' + leave.half_available + ' half' : '—'}
          hint={leave ? leave.full_used + ' full / ' + leave.half_used + ' half used this month' : 'No balance yet'}
          tone="violet"
        />
        <StatCard
          icon={FileCheck2}
          label="My pending requests"
          value={pendingTotal}
          hint={pendingTotal ? 'Awaiting a reviewer' : 'Nothing pending'}
          tone="amber"
        />
      </div>

      <div className="dashboard-grid">
        <Card
          title="Today at a glance"
          subtitle={fmtDate(data.date)}
          actions={
            can('attendance.view_attendance') ? (
              <Link to="/attendance" className="btn btn-ghost btn-sm">View attendance <ArrowRight size={15} /></Link>
            ) : null
          }
        >
          {can('attendance.view_attendance') ? (
            attendance ? (
              <div className="today-panel">
                <div className="today-status">
                  <div>
                    <span className="eyebrow">Current status</span>
                    <Badge status={attendance.status} />
                  </div>
                  <div className="today-total">
                    <span>Worked</span>
                    <strong>{fmtMinutes(attendance.total_work_minutes)}</strong>
                  </div>
                </div>
                <div className="timeline">
                  <div className="timeline-item">
                    <span className="timeline-dot dot-green" />
                    <div>
                      <small>Check in</small>
                      <strong>{fmtTime(attendance.check_in)}</strong>
                    </div>
                  </div>
                  <div className="timeline-item">
                    <span className="timeline-dot dot-amber" />
                    <div>
                      <small>Break</small>
                      <strong>{attendance.break_in ? fmtTime(attendance.break_in) + ' – ' + fmtTime(attendance.break_out) : '—'}</strong>
                    </div>
                  </div>
                  <div className="timeline-item">
                    <span className="timeline-dot dot-blue" />
                    <div>
                      <small>Check out</small>
                      <strong>{fmtTime(attendance.check_out)}</strong>
                    </div>
                  </div>
                </div>
                <div className="today-foot">
                  <span><Coffee size={15} /> Break time: {fmtMinutes(attendance.total_break_minutes)}</span>
                  <Link to="/attendance">Manage today <ArrowRight size={15} /></Link>
                </div>
              </div>
            ) : (
              <EmptyState
                icon={Timer}
                title="You have not checked in yet"
                description="Start your day by checking in. Your work and break hours will be calculated automatically."
                action={<Link to="/attendance" className="btn btn-primary">Go to attendance</Link>}
              />
            )
          ) : (
            <EmptyState
              icon={FolderKanban}
              title="Focus on delivery"
              description="Your role works with projects and work logs. Attendance is handled by the operations team."
              action={<Link to="/projects" className="btn btn-secondary">View projects</Link>}
            />
          )}
        </Card>

        <Card
          title="Approvals & team"
          subtitle="Live overview of items that need attention."
          actions={canApprove ? <Badge tone={approvalCount ? 'amber' : 'green'}>{approvalCount ? approvalCount + ' pending' : 'All clear'}</Badge> : null}
        >
          <div className="approval-list">
            {can('attendance.review_correction') ? (
              <Link to="/corrections" className="approval-row">
                <span className="approval-icon amber"><FileCheck2 size={18} /></span>
                <div>
                  <strong>Attendance corrections</strong>
                  <small>{data.pending_corrections || 0} awaiting review</small>
                </div>
                <ArrowRight size={16} />
              </Link>
            ) : null}
            {can('leaves.approve_leave') ? (
              <Link to="/leave" className="approval-row">
                <span className="approval-icon violet"><CalendarDays size={18} /></span>
                <div>
                  <strong>Leave requests</strong>
                  <small>{data.pending_leaves || 0} awaiting approval</small>
                </div>
                <ArrowRight size={16} />
              </Link>
            ) : null}
            {can('accounts.manage_roles') ? (
              <Link to="/users" className="approval-row">
                <span className="approval-icon blue"><Users size={18} /></span>
                <div>
                  <strong>People directory</strong>
                  <small>{data.user_stats ? data.user_stats.active + ' active of ' + data.user_stats.total + ' accounts' : 'Manage users'}</small>
                </div>
                <ArrowRight size={16} />
              </Link>
            ) : null}
            {!canApprove && !can('accounts.manage_roles') ? (
              <div className="approval-row static">
                <span className="approval-icon green"><ShieldCheck size={18} /></span>
                <div>
                  <strong>You are all caught up</strong>
                  <small>No approvals are assigned to your role.</small>
                </div>
              </div>
            ) : null}
          </div>

          {can('attendance.view_all_attendance') && data.team_attendance_today ? (
            <div className="team-snapshot">
              <div>
                <span className="team-snapshot-value">{data.team_attendance_today.present}</span>
                <small>present today</small>
              </div>
              <div>
                <span className="team-snapshot-value">{data.team_attendance_today.on_leave}</span>
                <small>on leave</small>
              </div>
              <div>
                <span className="team-snapshot-value">{data.team_attendance_today.total_active_users}</span>
                <small>active users</small>
              </div>
            </div>
          ) : null}
          {can('worklogs.view_all_worklogs') ? (
            <div className="team-hours">
              <ClipboardList size={16} />
              <span>{data.team_week_worklog_hours || 0} team hours logged this week</span>
            </div>
          ) : null}
        </Card>
      </div>

      <div className="dashboard-grid">
        <Card
          title="My projects"
          subtitle="Projects currently assigned to you."
          actions={<Link to="/projects" className="btn btn-ghost btn-sm">All projects <ArrowRight size={15} /></Link>}
        >
          {projects.loading ? (
            <div className="inline-loading"><Spinner size={18} /> Loading projects…</div>
          ) : firstProjectList.length ? (
            <div className="project-mini-list">
              {firstProjectList.map((project) => (
                <Link key={project.id} to={'/projects/' + project.id} className="project-mini">
                  <div className="project-mini-code">{project.code}</div>
                  <div className="project-mini-main">
                    <strong>{project.name}</strong>
                    <small>{project.client || 'Internal'} · {project.member_count} members</small>
                  </div>
                  <Badge status={project.status} />
                </Link>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={FolderKanban}
              title="No project assignments"
              description="A project manager can assign you to a project when work is ready."
            />
          )}
        </Card>

        <Card title="Quick actions" subtitle="Jump straight into the work.">
          <div className="quick-grid">
            {can('attendance.view_attendance') ? (
              <Link to="/attendance" className="quick-action">
                <span className="quick-icon indigo"><Clock3 size={19} /></span>
                <span><strong>Clock in / out</strong><small>Track today's hours</small></span>
              </Link>
            ) : null}
            {can('attendance.add_attendancecorrection') ? (
              <Link to="/corrections" className="quick-action">
                <span className="quick-icon amber"><FileCheck2 size={19} /></span>
                <span><strong>Missed attendance</strong><small>Submit a correction</small></span>
              </Link>
            ) : null}
            {can('leaves.add_leaverequest') ? (
              <Link to="/leave" className="quick-action">
                <span className="quick-icon violet"><CalendarDays size={19} /></span>
                <span><strong>Request leave</strong><small>Full, half or extra</small></span>
              </Link>
            ) : null}
            {can('worklogs.add_worklog') ? (
              <Link to="/worklogs" className="quick-action">
                <span className="quick-icon green"><ClipboardList size={19} /></span>
                <span><strong>Log today's work</strong><small>Record completed tasks</small></span>
              </Link>
            ) : null}
            {can('projects.add_project') ? (
              <Link to="/projects" className="quick-action">
                <span className="quick-icon blue"><FolderKanban size={19} /></span>
                <span><strong>Create a project</strong><small>Set up a new engagement</small></span>
              </Link>
            ) : null}
            {can('accounts.add_user') ? (
              <Link to="/users" className="quick-action">
                <span className="quick-icon slate"><UserCheck size={19} /></span>
                <span><strong>Add a teammate</strong><small>Create a user account</small></span>
              </Link>
            ) : null}
          </div>
        </Card>
      </div>

      {can('worklogs.view_all_worklogs') || can('attendance.view_all_attendance') ? (
        <div className="dashboard-note">
          <ShieldCheck size={18} />
          <span>
            You are viewing an elevated workspace. {statusLabel(user ? user.role_name : '')} permissions apply across the modules shown in the sidebar.
          </span>
        </div>
      ) : null}
    </div>
  )
}
