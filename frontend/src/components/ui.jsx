import { cloneElement, isValidElement, useEffect, useId } from 'react'
import { createPortal } from 'react-dom'
import { AlertTriangle, Inbox, Search, X } from 'lucide-react'
import { classNames, initials, statusLabel } from '../utils/format'

export function Spinner({ size }) {
  return <span className="spinner" style={{ width: size || 18, height: size || 18 }} />
}

export function FullScreenLoader() {
  return (
    <div className="screen-loader">
      <div className="screen-loader-mark">
        <Spinner size={26} />
      </div>
      <p>Loading your workspace…</p>
    </div>
  )
}

export function Avatar({ name, size }) {
  const palette = ['#4f46e5', '#0891b2', '#c026d3', '#ea580c', '#059669', '#2563eb', '#7c3aed', '#db2777']
  let hash = 0
  const value = name || '?'
  for (let index = 0; index < value.length; index += 1) {
    hash = value.charCodeAt(index) + ((hash << 5) - hash)
  }
  const color = palette[Math.abs(hash) % palette.length]
  return (
    <span
      className={'avatar avatar-' + (size || 'md')}
      style={{ backgroundColor: color }}
      title={name}
    >
      {initials(name)}
    </span>
  )
}

const TONE_BY_STATUS = {
  present: 'green',
  approved: 'green',
  active: 'green',
  success: 'green',
  half_day: 'amber',
  pending: 'amber',
  on_hold: 'amber',
  warning: 'amber',
  absent: 'red',
  rejected: 'red',
  danger: 'red',
  on_leave: 'blue',
  completed: 'indigo',
  cancelled: 'gray',
  holiday: 'gray',
  inactive: 'gray',
  manual: 'violet',
  correction: 'violet',
  leave: 'blue',
  auto: 'gray',
}

export function Badge({ status, tone, children }) {
  const resolved = tone || TONE_BY_STATUS[status] || 'gray'
  return <span className={'badge badge-' + resolved}>{children || statusLabel(status)}</span>
}

export function StatCard({ icon: Icon, label, value, hint, tone, footer }) {
  return (
    <div className="stat-card">
      <div className={'stat-icon stat-icon-' + (tone || 'indigo')}>
        {Icon ? <Icon size={20} /> : null}
      </div>
      <div className="stat-body">
        <span className="stat-label">{label}</span>
        <span className="stat-value">{value}</span>
        {hint ? <span className="stat-hint">{hint}</span> : null}
        {footer}
      </div>
    </div>
  )
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle ? <p>{subtitle}</p> : null}
      </div>
      {children ? <div className="page-actions">{children}</div> : null}
    </div>
  )
}

export function Card({ title, subtitle, actions, children, className, bodyClassName }) {
  return (
    <section className={classNames('card', className)}>
      {title || actions ? (
        <div className="card-head">
          <div>
            {title ? <h2>{title}</h2> : null}
            {subtitle ? <p>{subtitle}</p> : null}
          </div>
          {actions ? <div className="card-actions">{actions}</div> : null}
        </div>
      ) : null}
      <div className={classNames('card-body', bodyClassName)}>{children}</div>
    </section>
  )
}

export function Field({ label, htmlFor, error, hint, required, children, className }) {
  const generatedId = useId().replace(/:/g, '');
  const childId = isValidElement(children) && children.props.id ? children.props.id : generatedId;
  const fieldChild = isValidElement(children) ? cloneElement(children, { id: childId }) : children;
  return (
    <div className={classNames('field', className)}>
      {label ? (
        <label htmlFor={htmlFor || childId}>
          {label}
          {required ? <span className="required">*</span> : null}
        </label>
      ) : null}
      {fieldChild}
      {hint && !error ? <span className="field-hint">{hint}</span> : null}
      {error ? <span className="field-error">{error}</span> : null}
    </div>
  )
}

export function SearchInput({ value, onChange, placeholder }) {
  return (
    <div className="search-input">
      <Search size={16} />
      <input
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder || 'Search…'}
      />
    </div>
  )
}

export function Tabs({ tabs, active, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={active === tab.id}
          className={classNames('tab', active === tab.id && 'active')}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
          {tab.count !== undefined ? <span className="tab-count">{tab.count}</span> : null}
        </button>
      ))}
    </div>
  )
}

export function EmptyState({ title, description, action, icon: Icon }) {
  return (
    <div className="empty-state">
      <div className="empty-icon">{Icon ? <Icon size={26} /> : <Inbox size={26} />}</div>
      <h3>{title || 'Nothing here yet'}</h3>
      {description ? <p>{description}</p> : null}
      {action ? <div className="empty-action">{action}</div> : null}
    </div>
  )
}

export function Pagination({ page, count, pageSize, onChange }) {
  const pages = Math.max(1, Math.ceil(count / pageSize))
  if (count <= pageSize) return null
  const start = count === 0 ? 0 : (page - 1) * pageSize + 1
  const end = Math.min(page * pageSize, count)
  return (
    <div className="pagination">
      <span>
        Showing {start}–{end} of {count}
      </span>
      <div className="pagination-actions">
        <button type="button" className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          Previous
        </button>
        <span className="pagination-page">
          Page {page} of {pages}
        </span>
        <button type="button" className="btn btn-ghost btn-sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
          Next
        </button>
      </div>
    </div>
  )
}

export function Modal({ open, onClose, title, subtitle, children, footer, size }) {
  useEffect(() => {
    if (!open) return undefined
    const onKey = (event) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    document.body.classList.add('modal-open')
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.classList.remove('modal-open')
    }
  }, [open, onClose])

  if (!open) return null

  return createPortal(
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div
        className={'modal modal-' + (size || 'md')}
        role="dialog"
        aria-modal="true"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="modal-head">
          <div>
            <h2>{title}</h2>
            {subtitle ? <p>{subtitle}</p> : null}
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>
        <div className="modal-body">{children}</div>
        {footer ? <div className="modal-foot">{footer}</div> : null}
      </div>
    </div>,
    document.body
  )
}

export function ConfirmDialog({ open, title, message, confirmLabel, loading, tone, onConfirm, onClose }) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={title || 'Please confirm'}
      size="sm"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={loading}>
            Cancel
          </button>
          <button
            type="button"
            className={'btn ' + (tone === 'danger' ? 'btn-danger' : 'btn-primary')}
            onClick={onConfirm}
            disabled={loading}
          >
            {loading ? <Spinner size={16} /> : null}
            {confirmLabel || 'Confirm'}
          </button>
        </>
      }
    >
      <div className="confirm-message">
        <div className={'confirm-icon confirm-icon-' + (tone || 'primary')}>
          <AlertTriangle size={20} />
        </div>
        <p>{message}</p>
      </div>
    </Modal>
  )
}

export function InfoGrid({ items }) {
  return (
    <dl className="info-grid">
      {items.map((item) => (
        <div key={item.label}>
          <dt>{item.label}</dt>
          <dd>{item.value || '—'}</dd>
        </div>
      ))}
    </dl>
  )
}
