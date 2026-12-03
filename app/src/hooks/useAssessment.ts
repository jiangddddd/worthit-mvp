import { useEffect, useState } from 'react'
import { api, ensureSession } from '../lib/api'
import type { Assessment } from '../types'

export function useAssessment(id?: string) {
  const [data, setData] = useState<Assessment | null>(null)
  const [error, setError] = useState('')
  const [tick, setTick] = useState(0)
  useEffect(() => {
    if (!id) return
    let active = true
    let timer: ReturnType<typeof setTimeout>
    const load = async () => {
      try {
        await ensureSession()
        const result = await api<Assessment>(`/assessments/${id}`)
        if (!active) return
        setData(result); setError('')
        if (['PENDING', 'RUNNING'].includes(result.status)) timer = setTimeout(load, 1200)
      } catch (e) { if (active) setError(e instanceof Error ? e.message : '加载失败') }
    }
    load()
    return () => { active = false; clearTimeout(timer) }
  }, [id, tick])
  return { data, error, reload: () => setTick(v => v + 1) }
}
