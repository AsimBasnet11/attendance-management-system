import { useEffect, useMemo, useState } from 'react'
import {
  CalendarDays,
  Clock3,
  Coffee,
  LogIn,
  LogOut,
  Pause,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Timer,
} from 'lucide-react'
import { api, fieldErrors, getErrorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useGet, useList } from '../hooks/useList'
import {
  Avatar,
  Badge,
  Card,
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
import {
  fmtDate,
  fmtMinutes,
  fmtTime,
  fmtWeekday,
  isoFromLocal,
  monthInput,
  monthLabel,
  statusLabel,
  timeFromIso,
  todayInput,
} from '../utils/format'

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  { value: 'present', label: 'Present' },
  { value: 'half_day', label: 'Half day' },
  { value: 'absent', label: 'Absent' },
  { value: 'on_leave', label: 'On leave' },
  { value: 'holiday', label: 'Holiday' },
]

function AttendanceFormModal({ open, onClose, record, users, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({})
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (!open) return
    if (record) {
      setForm({
        user_id: record.user.id,
        date: record.date,
        check_in: timeFromIso(record.check_in),
        check_out: timeFromIso(record.check_out),
        break_in: timeFromIso(record.break_in),
        break_out: timeFromIso(record.break_out),
        note: record.note || '',
        user_name: record.user.full_name,
      })
    } else {
      setForm({
        user_id: '',
        date: todayInput(),
        check_in: '09:00',
        check_out: '18:00',
        break_in: '',
        break_out: '',
        note: '',
      })
    }
    setErrors({})
  }, [open, record])

  const set = (key, value) => setForm((current) => ({ ...current, [key]: value }))

  const submit = async (event) => {
    event.preventDefault()
    const payload = {
      date: form.date,
      check_in: isoFromLocal(form.date, form.check_in),
      check_out: isoFromLocal(form.date, form.check_out),
      break_in: isoFromLocal(form.date, form.break_in),
      break_out: isoFromLocal(form.date, form.break_out),
      note: form.note,
    }
    if (!record) payload.user_id = Number(form.user_id)
    setSaving(true)
    setErrors({})
    try {
      if (record) {
        await api.patch('/attendance/records/' + record.id + '/', payload)
        toast.success('Attendance record updated.')
      } else {
        await api.post('/attendance/records/', payload)
        toast.success('Attendance record created.')
      }
      onSaved()
      onClose()
    } catch (error) {
      setErrors(fieldErrors(error))
      if (!Object.keys(fieldErrors(error)).length) setErrors({ form: getErrorMessage(error) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={record ? 'Edit attendance record' : 'Add manual attendance'}
      subtitle={record ? record.user.full_name + ' · ' + fmtDate(record.date) : 'Use this for a missed or exceptional entry.'}
      size="lg"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="attendance-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null}
            {record ? 'Save changes' : 'Create record'}
          </button>
        </>
      }
    >
      <form id="attendance-form" onSubmit={submit} className="form-grid two-col">
        {!record ? (
          <Field label="Employee" required error={errors.user_id} className="span-2">
            <select value={form.user_id} onChange={(event) => set('user_id', event.target.value)} required>
              <option value="">Select an employee</option>
              {users.map((user) => (
                <option key={user.id} value={user.id}>
                  {user.full_name} ({user.employee_code})
                </option>
              ))}
            </select>
          </Field>
        ) : null}
        <Field label="Date" required error={errors.date}>
          <input type="date" value={form.date || ''} onChange={(event) => set('date', event.target.value)} required />
        </Field>
        <div className="field">
          <label>Calculated status</label>
          <div className="readonly-value">{record ? statusLabel(record.status) : 'Automatic on save'}</div>
        </div>
        <Field label="Check-in" error={errors.check_in}>
          <input type="time" value={form.check_in || ''} onChange={(event) => set('check_in', event.target.value)} />
        </Field>
        <Field label="Check-out" error={errors.check_out}>
          <input type="time" value={form.check_out || ''} onChange={(event) => set('check_out', event.target.value)} />
        </Field>
        <Field label="Break-in" error={errors.break_in}>
          <input type="time" value={form.break_in || ''} onChange={(event) => set('break_in', event.target.value)} />
        </Field>
        <Field label="Break-out" error={errors.break_out}>
          <input type="time" value={form.break_out || ''} onChange={(event) => set('break_out', event.target.value)} />
        </Field>
        <Field label="Note" className="span-2" hint="Optional context for this manual entry.">
          <textarea rows={3} value={form.note || ''} onChange={(event) => set('note', event.target.value)} />
        </Field>
        {errors.form ? <div className="form-error span-2">{errors.form}</div> : null}
      </form>
    </Modal>
  )
}

function CorrectionFormModal({ open, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({ date: todayInput(), check_in: '', check_out: '', reason: '' })
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) {
      setForm({ date: todayInput(), check_in: '', check_out: '', reason: '' })
      setErrors({})
    }
  }, [open])

  const submit = async (event) => {
    event.preventDefault()
    if (!form.check_in && !form.check_out) {
      setErrors({ form: 'Provide the missing check-in or check-out time.' })
      return
    }
    setSaving(true)
    setErrors({})
    try {
      await api.post('/attendance/corrections/', {
        date: form.date,
        requested_check_in: isoFromLocal(form.date, form.check_in),
        requested_check_out: isoFromLocal(form.date, form.check_out),
        reason: form.reason,
      })
      toast.success('Correction submitted for supervisor approval.')
      onSaved()
      onClose()
    } catch (error) {
      setErrors(fieldErrors(error))
      if (!Object.keys(fieldErrors(error)).length) setErrors({ form: getErrorMessage(error) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Submit a missed attendance correction"
      subtitle="Your supervisor will review and apply the corrected times."
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="correction-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null}
            Submit correction
          </button>
        </>
      }
    >
      <form id="correction-form" onSubmit={submit} className="form-grid">
        <Field label="Date" required error={errors.date}>
          <input type="date" max={todayInput()} value={form.date} onChange={(event) => setForm({ ...form, date: event.target.value })} required />
        </Field>
        <div className="form-grid two-col">
          <Field label="Correct check-in" error={errors.requested_check_in}>
            <input type="time" value={form.check_in} onChange={(event) => setForm({ ...form, check_in: event.target.value })} />
          </Field>
          <Field label="Correct check-out" error={errors.requested_check_out}>
            <input type="time" value={form.check_out} onChange={(event) => setForm({ ...form, check_out: event.target.value })} />
          </Field>
        </div>
        <Field label="Reason" required error={errors.reason} hint="At least 10 characters. Mention what prevented the original entry.">
          <textarea
            rows={4}
            value={form.reason}
            onChange={(event) => setForm({ ...form, reason: event.target.value })}
            minLength={10}
            required
            placeholder="e.g. I was at a client site without access to the portal."
          />
        </Field>
        {errors.form ? <div className="form-error">{errors.form}</div> : null}
        {errors.detail ? <div className="form-error">{errors.detail}</div> : null}
      </form>
    </Modal>
  )
}

export default function Attendance() {
  const { user, can } = useAuth()
  const toast = useToast()
  const canMine = can('attendance.view_attendance')
  const canTeam = can('attendance.view_all_attendance')
  const canManage = can('attendance.manage_attendance')
  const [tab, setTab] = useState(canMine ? 'mine' : 'team')
  const [month, setMonth] = useState(monthInput())
  const [now, setNow] = useState(new Date())
  const [actionLoading, setActionLoading] = useState('')
  const [teamDate, setTeamDate] = useState(todayInput())
  const [teamStatus, setTeamStatus] = useState('')
  const [teamSearch, setTeamSearch] = useState('')
  const [teamPage, setTeamPage] = useState(1)
  const [editRecord, setEditRecord] = useState(null)
  const [attendanceModal, setAttendanceModal] = useState(false)
  const [correctionModal, setCorrectionModal] = useState(false)

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000)
    return () => window.clearInterval(timer)
  }, [])

  const today = useGet('/attendance/records/today/')
  const myRecords = useList('/attendance/records/', { month, page_size: 200, ordering: '-date' })
  const teamRecords = useList('/attendance/records/', {
    date: teamDate,
    status: teamStatus || undefined,
    search: teamSearch || undefined,
    page: teamPage,
    page_size: 20,
    ordering: '-check_in',
  })
  const users = useList(canManage ? '/users/' : null, { page_size: 100, is_active: true, ordering: 'first_name' })

  const record = today.data ? today.data.record : null
  const onBreak = Boolean(record && record.break_in && !record.break_out)

  const mySummary = useMemo(() => {
    const items = myRecords.results || []
    return {
      work: items.reduce((total, item) => total + (item.total_work_minutes || 0), 0),
      breakTime: items.reduce((total, item) => total + (item.total_break_minutes || 0), 0),
      present: items.filter((item) => item.status === 'present').length,
      half: items.filter((item) => item.status === 'half_day').length,
      absent: items.filter((item) => item.status === 'absent').length,
      leave: items.filter((item) => item.status === 'on_leave').length,
    }
  }, [myRecords.results])

  const teamSummary = useMemo(() => {
    const items = teamRecords.results || []
    return {
      present: items.filter((item) => item.status === 'present').length,
      half: items.filter((item) => item.status === 'half_day').length,
      leave: items.filter((item) => item.status === 'on_leave').length,
      absent: items.filter((item) => item.status === 'absent').length,
    }
  }, [teamRecords.results])

  const runAction = async (endpoint, successMessage) => {
    setActionLoading(endpoint)
    try {
      await api.post('/attendance/records/' + endpoint + '/')
      toast.success(successMessage)
      await today.reload()
      await myRecords.reload()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setActionLoading('')
    }
  }

  const openCreate = () => {
    setEditRecord(null)
    setAttendanceModal(true)
  }

  const openEdit = (item) => {
    setEditRecord(item)
    setAttendanceModal(true)
  }

  const refreshAfterSave = () => {
    today.reload()
    myRecords.reload()
    teamRecords.reload()
  }

  const tabs = []
  if (canMine) tabs.push({ id: 'mine', label: 'My attendance' })
  if (canTeam) tabs.push({ id: 'team', label: 'Team attendance' })

  return (
    <div className="page-stack">
      <PageHeader
        title="Attendance"
        subtitle={canMine ? 'Track your day, review your history and correct missed entries.' : 'Review daily attendance across the team.'}
      >
        {can('attendance.add_attendancecorrection') ? (
          <button type="button" className="btn btn-secondary" onClick={() => setCorrectionModal(true)}>
            <RefreshCw size={16} /> Missed attendance
          </button>
        ) : null}
        {canManage && tab === 'team' ? (
          <button type="button" className="btn btn-primary" onClick={openCreate}>
            <Plus size={16} /> Add entry
          </button>
        ) : null}
      </PageHeader>

      {tabs.length > 1 ? <Tabs tabs={tabs} active={tab} onChange={setTab} /> : null}

      {tab === 'mine' ? (
        <div className="page-stack">
          <Card bodyClassName="clock-card-body">
            <div className="clock-panel">
              <div className="clock-left">
                <div className="clock-eyebrow">
                  <span className="live-dot" /> Live clock
                </div>
                <div className="clock-time">
                  {now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true })}
                </div>
                <div className="clock-date">
                  {now.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}
                </div>
                <div className="clock-status">
                  <Badge status={record ? record.status : 'absent'}>
                    {record ? statusLabel(record.status) : 'Not checked in'}
                  </Badge>
                  {onBreak ? <span className="break-live"><Coffee size={15} /> On break</span> : null}
                </div>
              </div>

              <div className="clock-right">
                <div className="clock-times">
                  <div>
                    <span><LogIn size={14} /> Check in</span>
                    <strong>{fmtTime(record ? record.check_in : null)}</strong>
                  </div>
                  <div>
                    <span><Coffee size={14} /> Break in</span>
                    <strong>{fmtTime(record ? record.break_in : null)}</strong>
                  </div>
                  <div>
                    <span><Play size={14} /> Break out</span>
                    <strong>{fmtTime(record ? record.break_out : null)}</strong>
                  </div>
                  <div>
                    <span><LogOut size={14} /> Check out</span>
                    <strong>{fmtTime(record ? record.check_out : null)}</strong>
                  </div>
                </div>

                <div className="clock-actions">
                  {!record || !record.check_in ? (
                    <button type="button" className="btn btn-primary" disabled={actionLoading === 'check-in'} onClick={() => runAction('check-in', 'Checked in. Have a productive day!')}>
                      {actionLoading === 'check-in' ? <Spinner size={16} /> : <LogIn size={16} />} Check in
                    </button>
                  ) : null}
                  {record && record.check_in && !record.check_out ? (
                    <>
                      {onBreak ? (
                        <button type="button" className="btn btn-secondary" disabled={actionLoading === 'break-out'} onClick={() => runAction('break-out', 'Break ended. Welcome back.')}>
                          {actionLoading === 'break-out' ? <Spinner size={16} /> : <Play size={16} />} End break
                        </button>
                      ) : (
                        <button type="button" className="btn btn-secondary" disabled={actionLoading === 'break-in'} onClick={() => runAction('break-in', 'Break started.')}>
                          {actionLoading === 'break-in' ? <Spinner size={16} /> : <Pause size={16} />} Start break
                        </button>
                      )}
                      <button type="button" className="btn btn-dark" disabled={actionLoading === 'check-out'} onClick={() => runAction('check-out', 'Checked out. Your work hours are updated.')}>
                        {actionLoading === 'check-out' ? <Spinner size={16} /> : <LogOut size={16} />} Check out
                      </button>
                    </>
                  ) : null}
                  {record && record.check_out ? (
                    <span className="clock-complete"><Clock3 size={16} /> Day complete · {fmtMinutes(record.total_work_minutes)} worked</span>
                  ) : null}
                </div>
              </div>
            </div>

            {record ? (
              <div className="clock-footer">
                <div><span>Total worked</span><strong>{fmtMinutes(record.total_work_minutes)}</strong></div>
                <div><span>Total break</span><strong>{fmtMinutes(record.total_break_minutes)}</strong></div>
                <div><span>Source</span><strong>{statusLabel(record.source)}</strong></div>
              </div>
            ) : null}
          </Card>

          <div className="stat-grid">
            <StatCard icon={Timer} label="Hours this month" value={fmtMinutes(mySummary.work)} hint={monthLabel(month)} />
            <StatCard icon={CalendarDays} label="Present days" value={mySummary.present} hint={mySummary.half + ' half day(s)'} tone="green" />
            <StatCard icon={Coffee} label="Break time" value={fmtMinutes(mySummary.breakTime)} hint="Across the selected month" tone="amber" />
            <StatCard icon={Clock3} label="Absent / leave" value={mySummary.absent + ' / ' + mySummary.leave} hint="Recorded days" tone="violet" />
          </div>

          <Card
            title="My attendance history"
            subtitle="Monthly records with calculated work and break durations."
            actions={
              <div className="inline-controls">
                <input type="month" aria-label="Month" value={month} onChange={(event) => setMonth(event.target.value)} />
                <button type="button" className="icon-btn" onClick={myRecords.reload} aria-label="Refresh"><RefreshCw size={16} /></button>
              </div>
            }
            bodyClassName="table-card-body"
          >
            {myRecords.loading ? (
              <div className="inline-loading"><Spinner size={20} /> Loading records…</div>
            ) : myRecords.error ? (
              <EmptyState title="Could not load attendance" description={myRecords.error} action={<button className="btn btn-primary" onClick={myRecords.reload}>Retry</button>} />
            ) : myRecords.results.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Check in</th>
                      <th>Check out</th>
                      <th>Break</th>
                      <th>Worked</th>
                      <th>Status</th>
                      <th>Source</th>
                    </tr>
                  </thead>
                  <tbody>
                    {myRecords.results.map((item) => (
                      <tr key={item.id}>
                        <td>
                          <div className="date-cell">
                            <strong>{fmtDate(item.date)}</strong>
                            <small>{fmtWeekday(item.date)}</small>
                          </div>
                        </td>
                        <td>{fmtTime(item.check_in)}</td>
                        <td>{fmtTime(item.check_out)}</td>
                        <td>{fmtMinutes(item.total_break_minutes)}</td>
                        <td className="strong-cell">{fmtMinutes(item.total_work_minutes)}</td>
                        <td><Badge status={item.status} /></td>
                        <td><span className="muted">{statusLabel(item.source)}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState
                icon={Clock3}
                title="No attendance in this month"
                description="Check in from the clock panel above, or submit a correction for a missed day."
              />
            )}
          </Card>
        </div>
      ) : null}

      {tab === 'team' ? (
        <div className="page-stack">
          <div className="stat-grid stat-grid-4">
            <StatCard icon={LogIn} label="Present" value={teamSummary.present} hint={fmtDate(teamDate)} tone="green" />
            <StatCard icon={Clock3} label="Half day" value={teamSummary.half} hint="Recorded for the day" tone="amber" />
            <StatCard icon={CalendarDays} label="On leave" value={teamSummary.leave} hint="Approved leave" tone="violet" />
            <StatCard icon={Timer} label="Absent" value={teamSummary.absent} hint="Short or missing hours" tone="red" />
          </div>

          <Card
            title="Daily attendance register"
            subtitle="Search and review every employee's attendance for a selected date."
            actions={
              <button type="button" className="icon-btn" onClick={teamRecords.reload} aria-label="Refresh"><RefreshCw size={16} /></button>
            }
            bodyClassName="table-card-body"
          >
            <div className="filter-bar">
              <input type="date" value={teamDate} onChange={(event) => { setTeamDate(event.target.value); setTeamPage(1) }} />
              <select value={teamStatus} onChange={(event) => { setTeamStatus(event.target.value); setTeamPage(1) }}>
                {STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </select>
              <SearchInput value={teamSearch} onChange={(value) => { setTeamSearch(value); setTeamPage(1) }} placeholder="Search employee…" />
              {canManage ? (
                <button type="button" className="btn btn-primary btn-sm" onClick={openCreate}>
                  <Plus size={15} /> Add entry
                </button>
              ) : null}
            </div>

            {teamRecords.loading ? (
              <div className="inline-loading"><Spinner size={20} /> Loading register…</div>
            ) : teamRecords.error ? (
              <EmptyState title="Could not load the register" description={teamRecords.error} action={<button className="btn btn-primary" onClick={teamRecords.reload}>Retry</button>} />
            ) : teamRecords.results.length ? (
              <>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Employee</th>
                        <th>Check in</th>
                        <th>Check out</th>
                        <th>Break</th>
                        <th>Worked</th>
                        <th>Status</th>
                        <th>Source</th>
                        {canManage ? <th></th> : null}
                      </tr>
                    </thead>
                    <tbody>
                      {teamRecords.results.map((item) => (
                        <tr key={item.id}>
                          <td>
                            <div className="person-cell">
                              <Avatar name={item.user.full_name} size="sm" />
                              <div>
                                <strong>{item.user.full_name}</strong>
                                <small>{item.user.employee_code} · {item.user.department || 'Unassigned'}</small>
                              </div>
                            </div>
                          </td>
                          <td>{fmtTime(item.check_in)}</td>
                          <td>{fmtTime(item.check_out)}</td>
                          <td>{fmtMinutes(item.total_break_minutes)}</td>
                          <td className="strong-cell">{fmtMinutes(item.total_work_minutes)}</td>
                          <td><Badge status={item.status} /></td>
                          <td><span className="muted">{statusLabel(item.source)}</span></td>
                          {canManage ? (
                            <td className="row-actions">
                              <button type="button" className="icon-btn" onClick={() => openEdit(item)} aria-label="Edit attendance"><Pencil size={15} /></button>
                            </td>
                          ) : null}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pagination page={teamPage} count={teamRecords.count} pageSize={20} onChange={setTeamPage} />
              </>
            ) : (
              <EmptyState
                icon={CalendarDays}
                title="No records for this date"
                description="Try a different date or clear the filters. Manual entries can be added when permitted."
              />
            )}
          </Card>
        </div>
      ) : null}

      <AttendanceFormModal
        open={attendanceModal}
        onClose={() => setAttendanceModal(false)}
        record={editRecord}
        users={users.results}
        onSaved={refreshAfterSave}
      />
      <CorrectionFormModal open={correctionModal} onClose={() => setCorrectionModal(false)} onSaved={() => {}} />
    </div>
  )
}
