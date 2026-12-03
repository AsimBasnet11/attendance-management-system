import { useCallback, useEffect, useState } from 'react'
import { api, getErrorMessage } from '../api/client'

export function useList(path, params) {
  const query = JSON.stringify(params || {})
  const [state, setState] = useState({ results: [], count: 0, loading: true, error: '' })

  const load = useCallback(async () => {
    if (!path) {
      setState({ results: [], count: 0, loading: false, error: '' })
      return
    }
    setState((current) => ({ ...current, loading: true, error: '' }))
    try {
      const { data } = await api.get(path, { params: JSON.parse(query) })
      const results = Array.isArray(data) ? data : data.results || []
      setState({
        results,
        count: Array.isArray(data) ? data.length : data.count || results.length,
        loading: false,
        error: '',
      })
    } catch (error) {
      setState({ results: [], count: 0, loading: false, error: getErrorMessage(error) })
    }
  }, [path, query])

  useEffect(() => {
    load()
  }, [load])

  return { ...state, reload: load }
}

export function useGet(path) {
  const [state, setState] = useState({ data: null, loading: Boolean(path), error: '' })

  const load = useCallback(async () => {
    if (!path) return
    setState((current) => ({ ...current, loading: true, error: '' }))
    try {
      const { data } = await api.get(path)
      setState({ data, loading: false, error: '' })
    } catch (error) {
      setState({ data: null, loading: false, error: getErrorMessage(error) })
    }
  }, [path])

  useEffect(() => {
    load()
  }, [load])

  return { ...state, reload: load, setData: (data) => setState({ data, loading: false, error: '' }) }
}
