export function fmtTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: true })
}

export function fmtDate(value) {
  if (!value) return '—'
  const date = typeof value === 'string' && value.length === 10 ? new Date(value + 'T00:00:00') : new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
}

export function fmtDateShort(value) {
  if (!value) return '—'
  const date = typeof value === 'string' && value.length === 10 ? new Date(value + 'T00:00:00') : new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' })
}

export function fmtWeekday(value) {
  if (!value) return ''
  const date = new Date(value + 'T00:00:00')
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleDateString('en-GB', { weekday: 'short' })
}

export function fmtMinutes(minutes) {
  const value = Number(minutes || 0)
  const hours = Math.floor(value / 60)
  const mins = value % 60
  return hours + 'h ' + String(mins).padStart(2, '0') + 'm'
}

export function fmtHours(hours) {
  return Number(hours || 0).toFixed(2).replace(/\.00$/, '') + 'h'
}

export function todayInput() {
  const now = new Date()
  return localDateString(now)
}

export function localDateString(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return year + '-' + month + '-' + day
}

export function monthInput() {
  return todayInput().slice(0, 7)
}

export function timeFromIso(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return String(date.getHours()).padStart(2, '0') + ':' + String(date.getMinutes()).padStart(2, '0')
}

export function dateFromIso(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return localDateString(date)
}

export function isoFromLocal(date, time) {
  if (!date || !time) return null
  const [year, month, day] = date.split('-').map(Number)
  const [hours, minutes] = time.split(':').map(Number)
  const local = new Date(year, month - 1, day, hours, minutes, 0, 0)
  if (Number.isNaN(local.getTime())) return null
  // Emit an explicit offset (e.g. +05:45) so the backend never has to guess
  // which timezone the typed wall-clock time belongs to.
  const pad = (value) => String(Math.abs(value)).padStart(2, '0')
  const offsetMinutes = -local.getTimezoneOffset()
  const sign = offsetMinutes >= 0 ? '+' : '-'
  const offset = sign + pad(Math.floor(Math.abs(offsetMinutes) / 60)) + ':' + pad(Math.abs(offsetMinutes) % 60)
  return (
    String(year).padStart(4, '0') + '-' + pad(month) + '-' + pad(day) +
    'T' + pad(hours) + ':' + pad(minutes) + ':00' + offset
  )
}

export function initials(name) {
  if (!name) return '?'
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}

export function monthLabel(value) {
  if (!value) return ''
  const parts = value.split('-')
  const date = new Date(Number(parts[0]), Number(parts[1]) - 1, 1)
  return date.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })
}

export function addDays(value, days) {
  const date = new Date(value + 'T00:00:00')
  date.setDate(date.getDate() + days)
  return localDateString(date)
}

export function statusLabel(status) {
  if (!status) return ''
  return status.replace(/_/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function classNames(...values) {
  return values.filter(Boolean).join(' ')
}

export function humanize(value) {
  if (!value) return ''
  return value.replace(/_/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}
