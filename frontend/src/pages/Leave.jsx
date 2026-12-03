import { useEffect, useMemo, useState } from 'react'
import {
  CalendarDays,
  CheckCircle2,
  Clock3,
  Pencil,
  Plus,
  RefreshCw,
  SlidersHorizontal,
  Trash2,
  XCircle,
} from 'lucide-react'
import { api, fieldErrors, getErrorMessage } from '../api/client'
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
  Pagination,
  Spinner,
  StatCard,
  Tabs,
} from '../components/ui'
import { fmtDate, monthInput, monthLabel, statusLabel, todayInput } from '../utils/format'

function RequestLeaveModal({ open, onClose, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({
    leave_type: 'full_day',
    start_date: todayInput(),
    end_date: todayInput(),
    half_day_period: 'first_half',
    reason: '',
  })
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (open) {
      setForm({
        leave_type: 'full_day',
        start_date: todayInput(),
        end_date: todayInput(),
        half_day_period: 'first_half',
        reason: '',
      })
      setErrors({})
    }
  }, [open])

  const set = (key, value) => {
    setForm((current) => {
      const next = { ...current, [key]: value }
      if (key === 'leave_type' && value === 'half_day') next.end_date = next.start_date
      if (key === 'start_date' && next.leave_type === 'half_day') next.end_date = value
      return next
    })
  }

  const submit = async (event) => {
    event.preventDefault()
    setSaving(true)
    setErrors({})
    try {
      await api.post('/leaves/', {
        leave_type: form.leave_type,
        start_date: form.start_date,
        end_date: form.leave_type === 'half_day' ? form.start_date : form.end_date,
        half_day_period: form.leave_type === 'half_day' ? form.half_day_period : '',
        reason: form.reason,
      })
      toast.success('Leave request submitted for approval.')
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
      title="Request leave"
      subtitle="Each month includes one full day and one half day. Additional leave needs manual approval."
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="leave-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null} Submit request
          </button>
        </>
      }
    >
      <form id="leave-form" onSubmit={submit} className="form-grid">
        <Field label="Leave type" required error={errors.leave_type}>
          <select value={form.leave_type} onChange={(event) => set('leave_type', event.target.value)}>
            <option value="full_day">Full day</option>
            <option value="half_day">Half day</option>
            <option value="extra">Additional / long leave</option>
          </select>
        </Field>
        <div className="form-grid two-col">
          <Field label={form.leave_type === 'half_day' ? 'Date' : 'Start date'} required error={errors.start_date}>
            <input type="date" value={form.start_date} onChange={(event) => set('start_date', event.target.value)} required />
          </Field>
          {form.leave_type !== 'half_day' ? (
            <Field label="End date" required error={errors.end_date}>
              <input type="date" min={form.start_date} value={form.end_date} onChange={(event) => set('end_date', event.target.value)} required />
            </Field>
          ) : (
            <Field label="Half of day" required error={errors.half_day_period}>
              <select value={form.half_day_period} onChange={(event) => set('half_day_period', event.target.value)}>
                <option value="first_half">First half</option>
                <option value="second_half">Second half</option>
              </select>
            </Field>
          )}
        </div>
        {form.leave_type === 'extra' ? (
          <div className="inline-note">
            <SlidersHorizontal size={16} />
            <span>Additional leave is recorded separately and does not consume your monthly full/half-day quota. An administrator must approve it.</span>
          </div>
        ) : null}
        <Field label="Reason" required error={errors.reason} hint="At least 10 characters.">
          <textarea rows={4} minLength={10} required value={form.reason} onChange={(event) => set('reason', event.target.value)} placeholder="Describe the reason for your leave…" />
        </Field>
        {errors.form ? <div className="form-error">{errors.form}</div> : null}
        {errors.detail ? <div className="form-error">{errors.detail}</div> : null}
      </form>
    </Modal>
  )
}

function BalanceAdjustModal({ open, onClose, balance, onSaved }) {
  const toast = useToast()
  const [form, setForm] = useState({ adjustment_full_days: 0, adjustment_half_days: 0 })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (open && balance) {
      setForm({
        adjustment_full_days: balance.adjustment_full_days,
        adjustment_half_days: balance.adjustment_half_days,
      })
      setError('')
    }
  }, [open, balance])

  const submit = async (event) => {
    event.preventDefault()
    setSaving(true)
    setError('')
    try {
      await api.patch('/leave-balances/' + balance.id + '/', {
        adjustment_full_days: Number(form.adjustment_full_days),
        adjustment_half_days: Number(form.adjustment_half_days),
      })
      toast.success('Leave balance updated.')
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
      title="Adjust leave balance"
      subtitle={balance ? balance.user.full_name + ' · ' + monthLabel(balance.period) : ''}
      size="sm"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="balance-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null} Save adjustment
          </button>
        </>
      }
    >
      <form id="balance-form" onSubmit={submit} className="form-grid">
        <div className="inline-note">
          <SlidersHorizontal size={16} />
          <span>Use positive values to grant extra leave and negative values to reduce the entitlement. Existing usage is calculated from approved requests.</span>
        </div>
        <div className="form-grid two-col">
          <Field label="Full-day adjustment">
            <input type="number" step="1" value={form.adjustment_full_days} onChange={(event) => setForm({ ...form, adjustment_full_days: event.target.value })} />
          </Field>
          <Field label="Half-day adjustment">
            <input type="number" step="1" value={form.adjustment_half_days} onChange={(event) => setForm({ ...form, adjustment_half_days: event.target.value })} />
          </Field>
        </div>
        {error ? <div className="form-error">{error}</div> : null}
      </form>
    </Modal>
  )
}

export default function Leave() {
  const { can } = useAuth()
  const toast = useToast()
  const canApprove = can('leaves.approve_leave')
  const canRequest = can('leaves.add_leaverequest')
  const canViewAll = can('leaves.view_all_leave')
  const canAdjust = can('leaves.manage_leave_balance')
  const [tab, setTab] = useState('mine')
  const [requestOpen, setRequestOpen] = useState(false)
  const [selected, setSelected] = useState(null)
  const [reviewNote, setReviewNote] = useState('')
  const [reviewAction, setReviewAction] = useState('')
  const [cancelTarget, setCancelTarget] = useState(null)
  const [cancelling, setCancelling] = useState(false)
  const [balanceMonth, setBalanceMonth] = useState(monthInput())
  const [adjustTarget, setAdjustTarget] = useState(null)

  const current = useGet('/leave-balances/current/')
  const myLeaves = useList('/leaves/', { mine: true, page_size: 50, ordering: '-start_date' })
  const approvals = useList(canApprove ? '/leaves/' : null, { status: 'pending', page_size: 50, ordering: 'start_date' })
  const balances = useList(canViewAll ? '/leave-balances/' : null, {
    year: Number(balanceMonth.slice(0, 4)),
    month: Number(balanceMonth.slice(5, 7)),
    page_size: 100,
    ordering: 'user__first_name',
  })

  const balance = current.data
  const pendingMine = (myLeaves.results || []).filter((item) => item.status === 'pending').length
  const approvedMine = (myLeaves.results || []).filter((item) => item.status === 'approved').length

  const tabs = [{ id: 'mine', label: 'My leave', count: pendingMine }]
  if (canApprove) tabs.push({ id: 'approvals', label: 'Approvals', count: approvals.count })
  if (canViewAll) tabs.push({ id: 'balances', label: 'Monthly balances' })

  const refreshAll = () => {
    current.reload()
    myLeaves.reload()
    if (canApprove) approvals.reload()
    if (canViewAll) balances.reload()
  }

  const openReview = (leave) => {
    setSelected(leave)
    setReviewNote('')
    setReviewAction('')
  }

  const decide = async (action) => {
    if (!selected) return
    setReviewAction(action)
    try {
      await api.post('/leaves/' + selected.id + '/' + action + '/', { note: reviewNote })
      toast.success(action === 'approve' ? 'Leave approved and attendance marked.' : 'Leave request rejected.')
      setSelected(null)
      refreshAll()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setReviewAction('')
    }
  }

  const cancelLeave = async () => {
    if (!cancelTarget) return
    setCancelling(true)
    try {
      await api.delete('/leaves/' + cancelTarget.id + '/')
      toast.success('Leave request cancelled.')
      setCancelTarget(null)
      refreshAll()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setCancelling(false)
    }
  }

  return (
    <div className="page-stack">
      <PageHeader
        title="Leave management"
        subtitle="Monthly full and half-day entitlements, additional leave and approvals."
      >
        {canRequest ? (
          <button type="button" className="btn btn-primary" onClick={() => setRequestOpen(true)}>
            <Plus size={16} /> Request leave
          </button>
        ) : null}
      </PageHeader>

      {tabs.length > 1 ? <Tabs tabs={tabs} active={tab} onChange={setTab} /> : null}

      {tab === 'mine' ? (
        <div className="page-stack">
          <div className="leave-balance-grid">
            <div className="leave-balance-card full">
              <div className="leave-balance-head">
                <span className="leave-balance-icon"><CalendarDays size={20} /></span>
                <span className="badge badge-indigo">{monthLabel(monthInput())}</span>
              </div>
              <div className="leave-balance-value">
                {balance ? balance.full_available : '—'}
                <span>full day{balance && balance.full_available === 1 ? '' : 's'} left</span>
              </div>
              <div className="leave-balance-meta">
                <span>Entitlement {balance ? balance.full_entitlement : 1}</span>
                <span>Used {balance ? balance.full_days_used : 0}</span>
                {balance && balance.adjustment_full_days ? <span>Adjustment {balance.adjustment_full_days > 0 ? '+' : ''}{balance.adjustment_full_days}</span> : null}
              </div>
            </div>
            <div className="leave-balance-card half">
              <div className="leave-balance-head">
                <span className="leave-balance-icon"><Clock3 size={20} /></span>
                <span className="badge badge-violet">Half day</span>
              </div>
              <div className="leave-balance-value">
                {balance ? balance.half_available : '—'}
                <span>half day{balance && balance.half_available === 1 ? '' : 's'} left</span>
              </div>
              <div className="leave-balance-meta">
                <span>Entitlement {balance ? balance.half_entitlement : 1}</span>
                <span>Used {balance ? balance.half_days_used : 0}</span>
                {balance && balance.adjustment_half_days ? <span>Adjustment {balance.adjustment_half_days > 0 ? '+' : ''}{balance.adjustment_half_days}</span> : null}
              </div>
            </div>
            <div className="leave-balance-note">
              <h3>How it works</h3>
              <p>Every user receives one full day and one half day each calendar month. Additional or longer leave can be requested and approved manually without consuming this quota.</p>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setRequestOpen(true)} disabled={!canRequest}>
                <Plus size={15} /> New request
              </button>
            </div>
          </div>

          <div className="stat-grid">
            <StatCard icon={Clock3} label="Pending requests" value={pendingMine} hint="Awaiting approval" tone="amber" />
            <StatCard icon={CheckCircle2} label="Approved requests" value={approvedMine} hint="Recent leave history" tone="green" />
            <StatCard icon={CalendarDays} label="Full days used" value={balance ? balance.full_days_used : 0} hint="This month" tone="indigo" />
            <StatCard icon={XCircle} label="Half days used" value={balance ? balance.half_days_used : 0} hint="This month" tone="violet" />
          </div>

          <Card
            title="My leave requests"
            subtitle="Full, half and additional leave with their approval status."
            actions={<button type="button" className="icon-btn" onClick={refreshAll} aria-label="Refresh"><RefreshCw size={16} /></button>}
            bodyClassName="table-card-body"
          >
            {myLeaves.loading ? (
              <div className="inline-loading"><Spinner size={20} /> Loading leave requests…</div>
            ) : myLeaves.results.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Type</th>
                      <th>Dates</th>
                      <th>Days</th>
                      <th>Reason</th>
                      <th>Status</th>
                      <th>Reviewed by</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {myLeaves.results.map((item) => (
                      <tr key={item.id}>
                        <td><strong>{item.leave_type_display}</strong></td>
                        <td>
                          {fmtDate(item.start_date)}
                          {item.end_date !== item.start_date ? ' – ' + fmtDate(item.end_date) : ''}
                          {item.leave_type === 'half_day' && item.half_day_period_display ? (
                            <div className="muted small">{item.half_day_period_display}</div>
                          ) : null}
                        </td>
                        <td>{Number(item.days)}</td>
                        <td><span className="truncate-cell" title={item.reason}>{item.reason}</span></td>
                        <td><Badge status={item.status} /></td>
                        <td>{item.reviewed_by ? item.reviewed_by.full_name : <span className="muted">—</span>}</td>
                        <td className="row-actions">
                          {item.status === 'pending' ? (
                            <button type="button" className="icon-btn danger" onClick={() => setCancelTarget(item)} aria-label="Cancel leave">
                              <Trash2 size={16} />
                            </button>
                          ) : (
                            <button type="button" className="icon-btn" onClick={() => openReview(item)} aria-label="View leave">
                              <Clock3 size={16} />
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState
                icon={CalendarDays}
                title="No leave requests yet"
                description="Request a full day, half day or additional leave. Approved leave is marked in your attendance automatically."
                action={canRequest ? <button className="btn btn-primary" onClick={() => setRequestOpen(true)}>Request leave</button> : null}
              />
            )}
          </Card>
        </div>
      ) : null}

      {tab === 'approvals' && canApprove ? (
        <Card
          title="Pending leave approvals"
          subtitle="Approving leave deducts from the employee's monthly balance and marks attendance."
          actions={<button type="button" className="icon-btn" onClick={refreshAll} aria-label="Refresh"><RefreshCw size={16} /></button>}
          bodyClassName="table-card-body"
        >
          {approvals.loading ? (
            <div className="inline-loading"><Spinner size={20} /> Loading approvals…</div>
          ) : approvals.results.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Type</th>
                    <th>Dates</th>
                    <th>Days</th>
                    <th>Reason</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {approvals.results.map((item) => (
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
                      <td>{item.leave_type_display}</td>
                      <td>{fmtDate(item.start_date)}{item.end_date !== item.start_date ? ' – ' + fmtDate(item.end_date) : ''}</td>
                      <td>{Number(item.days)}</td>
                      <td><span className="truncate-cell" title={item.reason}>{item.reason}</span></td>
                      <td className="row-actions">
                        <button type="button" className="btn btn-sm btn-secondary" onClick={() => openReview(item)}>Review</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState icon={CheckCircle2} title="No pending leave requests" description="All leave requests have been reviewed." />
          )}
        </Card>
      ) : null}

      {tab === 'balances' && canViewAll ? (
        <Card
          title="Monthly leave balances"
          subtitle="Entitlements, manual adjustments and usage for every active employee."
          actions={
            <div className="inline-controls">
              <input type="month" value={balanceMonth} onChange={(event) => setBalanceMonth(event.target.value)} />
              <button type="button" className="icon-btn" onClick={balances.reload} aria-label="Refresh"><RefreshCw size={16} /></button>
            </div>
          }
          bodyClassName="table-card-body"
        >
          {balances.loading ? (
            <div className="inline-loading"><Spinner size={20} /> Loading balances…</div>
          ) : balances.results.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Full entitlement</th>
                    <th>Full used</th>
                    <th>Full available</th>
                    <th>Half entitlement</th>
                    <th>Half used</th>
                    <th>Half available</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {balances.results.map((item) => (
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
                      <td>{item.full_entitlement + item.adjustment_full_days}</td>
                      <td>{item.full_days_used}</td>
                      <td><strong className={item.full_available <= 0 ? 'text-danger' : 'text-success'}>{item.full_available}</strong></td>
                      <td>{item.half_entitlement + item.adjustment_half_days}</td>
                      <td>{item.half_days_used}</td>
                      <td><strong className={item.half_available <= 0 ? 'text-danger' : 'text-success'}>{item.half_available}</strong></td>
                      <td className="row-actions">
                        {canAdjust ? (
                          <button type="button" className="icon-btn" onClick={() => setAdjustTarget(item)} aria-label="Adjust balance"><Pencil size={15} /></button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState icon={CalendarDays} title="No balances for this month" description="Balances are created automatically for active users." />
          )}
        </Card>
      ) : null}

      <RequestLeaveModal open={requestOpen} onClose={() => setRequestOpen(false)} onSaved={refreshAll} />
      <BalanceAdjustModal open={Boolean(adjustTarget)} onClose={() => setAdjustTarget(null)} balance={adjustTarget} onSaved={refreshAll} />

      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title="Leave request"
        subtitle={selected ? selected.user.full_name + ' · ' + selected.leave_type_display : ''}
        size="lg"
        footer={
          selected ? (
            <>
              <button type="button" className="btn btn-ghost" onClick={() => setSelected(null)}>Close</button>
              {canApprove && selected.status === 'pending' ? (
                <>
                  <button type="button" className="btn btn-danger" disabled={Boolean(reviewAction)} onClick={() => decide('reject')}>
                    {reviewAction === 'reject' ? <Spinner size={16} /> : <XCircle size={16} />} Reject
                  </button>
                  <button type="button" className="btn btn-primary" disabled={Boolean(reviewAction)} onClick={() => decide('approve')}>
                    {reviewAction === 'approve' ? <Spinner size={16} /> : <CheckCircle2 size={16} />} Approve leave
                  </button>
                </>
              ) : null}
            </>
          ) : null
        }
      >
        {selected ? (
          <div className="page-stack-sm">
            <InfoGrid
              items={[
                { label: 'Employee', value: selected.user.full_name },
                { label: 'Type', value: selected.leave_type_display },
                { label: 'Start date', value: fmtDate(selected.start_date) },
                { label: 'End date', value: fmtDate(selected.end_date) },
                { label: 'Days', value: String(Number(selected.days)) },
                { label: 'Half', value: selected.half_day_period_display || '—' },
                { label: 'Status', value: statusLabel(selected.status) },
                { label: 'Reviewed by', value: selected.reviewed_by ? selected.reviewed_by.full_name : 'Not reviewed' },
              ]}
            />
            <div>
              <span className="section-label">Reason</span>
              <p className="reason-box">{selected.reason}</p>
            </div>
            {selected.review_note ? (
              <div>
                <span className="section-label">Reviewer note</span>
                <p className="reason-box">{selected.review_note}</p>
              </div>
            ) : null}
            {canApprove && selected.status === 'pending' ? (
              <Field label="Review note" hint="Optional. Shared with the employee.">
                <textarea rows={3} value={reviewNote} onChange={(event) => setReviewNote(event.target.value)} placeholder="Add a note for this decision…" />
              </Field>
            ) : null}
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancel leave request"
        message="This pending leave request will be cancelled. You can submit a new request later."
        confirmLabel="Cancel leave"
        tone="danger"
        loading={cancelling}
        onConfirm={cancelLeave}
        onClose={() => setCancelTarget(null)}
      />
    </div>
  )
}
