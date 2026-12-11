import axios from 'axios'

// In production Django serves this app, so the API is same-origin at /api.
// Locally Vite (5173) calls Django on 8000. Set VITE_API_URL only when the
// frontend is hosted separately from the backend.
const baseURL = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8000/api' : '/api')

export const api = axios.create({ baseURL })

export function getAccessToken() {
  return localStorage.getItem('access')
}

export function setTokens(access, refresh) {
  if (access) localStorage.setItem('access', access)
  if (refresh) localStorage.setItem('refresh', refresh)
}

export function clearTokens() {
  localStorage.removeItem('access')
  localStorage.removeItem('refresh')
}

api.interceptors.request.use((config) => {
  const token = getAccessToken()
  if (token) {
    config.headers.Authorization = 'Bearer ' + token
  }
  return config
})

let refreshPromise = null

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config
    const status = error.response ? error.response.status : null
    const refresh = localStorage.getItem('refresh')

    if (status === 401 && original && !original._retry && refresh && !original.url.includes('/auth/login/')) {
      original._retry = true
      try {
        if (!refreshPromise) {
          refreshPromise = axios.post(baseURL + '/auth/refresh/', { refresh })
        }
        const response = await refreshPromise
        refreshPromise = null
        setTokens(response.data.access, response.data.refresh)
        original.headers.Authorization = 'Bearer ' + response.data.access
        return api(original)
      } catch (refreshError) {
        refreshPromise = null
        clearTokens()
        if (!window.location.pathname.startsWith('/login')) {
          window.location.assign('/login')
        }
      }
    }
    return Promise.reject(error)
  }
)

export function getErrorMessage(error) {
  if (!error) return 'Something went wrong. Please try again.'
  const data = error.response ? error.response.data : null
  if (data) {
    if (typeof data === 'string') return data
    if (data.detail) return data.detail
    if (data.errors && typeof data.errors === 'object') {
      const firstKey = Object.keys(data.errors)[0]
      const value = data.errors[firstKey]
      if (Array.isArray(value) && value.length) return firstKey + ': ' + value[0]
      if (typeof value === 'string') return firstKey + ': ' + value
    }
  }
  if (error.message === 'Network Error') {
    return 'Cannot reach the API server. Is Django running on port 8000?'
  }
  return error.message || 'Something went wrong. Please try again.'
}

export function fieldErrors(error) {
  const data = error && error.response ? error.response.data : null
  if (data && data.errors && typeof data.errors === 'object') {
    const result = {}
    Object.keys(data.errors).forEach((key) => {
      const value = data.errors[key]
      result[key] = Array.isArray(value) ? value[0] : String(value)
    })
    return result
  }
  return {}
}
