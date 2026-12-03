import { useEffect, useMemo, useState } from 'react'
import {
  CheckCircle2,
  Clock3,
  Eye,
  FileCheck2,
  Plus,
  RefreshCw,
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
  SearchInput,
  Spinner,
  StatCard,
} from '../components/ui'
import { fmtDate, fmtTime, isoFromLocal, statusLabel, todayInput } from '../utils/format'

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  { value: 'pending', label: 'Pending' },
  { value: 'approved', label: 'Approved' },
  { value: 'rejected', label: 'Rejected' },
]

function NewCorrectionModal({ open, onClose, onSaved }) {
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
      toast.success('Correction submitted for review.')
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
      title="Submit missed attendance"
      subtitle="Provide the correct times and a clear reason for your supervisor."
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
          <button type="submit" form="new-correction" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size={16} /> : null} Submit request
          </button>
        </>
      }
    >
      <form id="new-correction" onSubmit={submit} className="form-grid">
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
        <Field label="Reason" required error={errors.reason} hint="Minimum 10 characters.">
          <textarea
            rows={4}
            minLength={10}
            required
            value={form.reason}
            onChange={(event) => setForm({ ...form, reason: event.target.value })}
            placeholder="Explain why the attendance entry is missing or incorrect."
          />
        </Field>
        {errors.form ? <div className="form-error">{errors.form}</div> : null}
        {errors.detail ? <div className="form-error">{errors.detail}</div> : null}
      </form>
    </Modal>
  )
}

export default function Corrections() {
  const { can } = useAuth()
  const toast = useToast()
  const isReviewer = can('attendance.review_correction')
  const canSubmit = can('attendance.add_attendancecorrection')
  const [status, setStatus] = useState(isReviewer ? 'pending' : '')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [newOpen, setNewOpen] = useState(false)
  const [selected, setSelected] = useState(null)
  const [reviewNote, setReviewNote] = useState('')
  const [reviewAction, setReviewAction] = useState('')
  const [cancelTarget, setCancelTarget] = useState(null)
  const [cancelling, setCancelling] = useState(false)

  const summary = useGet('/attendance/corrections/summary/')
  const list = useList('/attendance/corrections/', {
    status: status || undefined,
    search: search || undefined,
    page,
    page_size: 20,
    ordering: '-created_at',
  })

  const counts = summary.data || { pending: 0, approved: 0, rejected: 0, total: 0 }

  const refreshAll = () => {
    summary.reload()
    list.reload()
  }

  const openReview = (correction) => {
    setSelected(correction)
    setReviewNote('')
    setReviewAction('')
  }

  const decide = async (action) => {
    if (!selected) return
    setReviewAction(action)
    try {
      await api.post('/attendance/corrections/' + selected.id + '/' + action + '/', { note: reviewNote })
      toast.success(action === 'approve' ? 'Correction approved and attendance updated.' : 'Correction rejected.')
      setSelected(null)
      refreshAll()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setReviewAction('')
    }
  }

  const cancelRequest = async () => {
    if (!cancelTarget) return
    setCancelling(true)
    try {
      await api.delete('/attendance/corrections/' + cancelTarget.id + '/')
      toast.success('Correction request cancelled.')
      setCancelTarget(null)
      refreshAll()
    } catch (error) {
      toast.error(getErrorMessage(error))
    } finally {
      setCancelling(false)
    }
  }

  const pendingSelected = selected && selected.status === 'pending'

  return (
    <div className="page-stack">
      <PageHeader
        title="Attendance corrections"
        subtitle={isReviewer ? 'Review missed check-ins and check-outs submitted by the team.' : 'Submit and track your missed attendance requests.'}
      >
        {canSubmit ? (
          <button type="button" className="btn btn-primary" onClick={() => setNewOpen(true)}>
            <Plus size={16} /> New correction
          </button>
        ) : null}
      </PageHeader>

      <div className="stat-grid">
        <StatCard icon={Clock3} label="Pending review" value={counts.pending} hint="Awaiting supervisor action" tone="amber" />
        <StatCard icon={CheckCircle2} label="Approved" value={counts.approved} hint="Applied to attendance" tone="green" />
        <StatCard icon={XCircle} label="Rejected" value={counts.rejected} hint="Not applied" tone="red" />
        <StatCard icon={FileCheck2} label="Total requests" value={counts.total} hint="All corrections in scope" tone="violet" />
      </div>

      <Card
        title={isReviewer ? 'Review queue' : 'My correction requests'}
        subtitle={isReviewer ? 'Approve a request to update the employee attendance record automatically.' : 'You can cancel a request while it is still pending.'}
        actions={<button type="button" className="icon-btn" onClick={refreshAll} aria-label="Refresh"><RefreshCw size={16} /></button>}
        bodyClassName="table-card-body"
      >
        <div className="filter-bar">
          <select value={status} onChange={(event) => { setStatus(event.target.value); setPage(1) }}>
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
          <SearchInput value={search} onChange={(value) => { setSearch(value); setPage(1) }} placeholder="Search employee or reason…" />
        </div>

        {list.loading ? (
          <div className="inline-loading"><Spinner size={20} /> Loading corrections…</div>
        ) : list.error ? (
          <EmptyState title="Could not load corrections" description={list.error} action={<button className="btn btn-primary" onClick={list.reload}>Retry</button>} />
        ) : list.results.length ? (
          <>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Date</th>
                    <th>Requested times</th>
                    <th>Reason</th>
                    <th>Status</th>
                    <th>Reviewed by</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {list.results.map((item) => (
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
                        <div className="stacked-times">
                          <span>In: <strong>{fmtTime(item.requested_check_in)}</strong></span>
                          <span>Out: <strong>{fmtTime(item.requested_check_out)}</strong></span>
                        </div>
                      </td>
                      <td><span className="truncate-cell" title={item.reason}>{item.reason}</span></td>
                      <td><Badge status={item.status} /></td>
                      <td>{item.reviewed_by ? item.reviewed_by.full_name : <span className="muted">—</span>}</td>
                      <td className="row-actions">
                        {isReviewer && item.status === 'pending' ? (
                          <button type="button" className="btn btn-sm btn-secondary" onClick={() => openReview(item)}>
                            Review
                          </button>
                        ) : (
                          <button type="button" className="icon-btn" onClick={() => openReview(item)} aria-label="View correction">
                            <Eye size={16} />
                          </button>
                        )}
                        {!isReviewer && item.status === 'pending' ? (
                          <button type="button" className="icon-btn danger" onClick={() => setCancelTarget(item)} aria-label="Cancel request">
                            <Trash2 size={16} />
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} count={list.count} pageSize={20} onChange={setPage} />
          </>
        ) : (
          <EmptyState
            icon={FileCheck2}
            title={status === 'pending' ? 'No pending corrections' : 'No correction requests found'}
            description={canSubmit ? 'If you missed a check-in or check-out, submit a correction with the correct times.' : 'Requests submitted by the team will appear here.'}
            action={canSubmit ? <button className="btn btn-primary" onClick={() => setNewOpen(true)}>Submit a correction</button> : null}
          />
        )}
      </Card>

      <NewCorrectionModal open={newOpen} onClose={() => setNewOpen(false)} onSaved={refreshAll} />

      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title="Correction request"
        subtitle={selected ? selected.user.full_name + ' · ' + fmtDate(selected.date) : ''}
        size="lg"
        footer={
          selected ? (
            <>
              <button type="button" className="btn btn-ghost" onClick={() => setSelected(null)}>Close</button>
              {isReviewer && pendingSelected ? (
                <>
                  <button type="button" className="btn btn-danger" disabled={Boolean(reviewAction)} onClick={() => decide('reject')}>
                    {reviewAction === 'reject' ? <Spinner size={16} /> : <XCircle size={16} />} Reject
                  </button>
                  <button type="button" className="btn btn-primary" disabled={Boolean(reviewAction)} onClick={() => decide('approve')}>
                    {reviewAction === 'approve' ? <Spinner size={16} /> : <CheckCircle2 size={16} />} Approve & apply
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
                { label: 'Employee code', value: selected.user.employee_code },
                { label: 'Date', value: fmtDate(selected.date) },
                { label: 'Status', value: statusLabel(selected.status) },
                { label: 'Requested check-in', value: fmtTime(selected.requested_check_in) },
                { label: 'Requested check-out', value: fmtTime(selected.requested_check_out) },
                { label: 'Submitted on', value: fmtDate(selected.created_at) },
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
            {isReviewer && pendingSelected ? (
              <Field label="Review note" hint="Optional. Shared with the employee.">
                <textarea rows={3} value={reviewNote} onChange={(event) => setReviewNote(event.target.value)} placeholder="Add context for your decision…" />
              </Field>
            ) : null}
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancel correction request"
        message="This pending request will be removed. You can submit a new one later if needed."
        confirmLabel="Cancel request"
        tone="danger"
        loading={cancelling}
        onConfirm={cancelRequest}
        onClose={() => setCancelTarget(null)}
      />
    </div>
  )
}
