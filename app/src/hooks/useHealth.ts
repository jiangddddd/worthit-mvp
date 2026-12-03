import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import type { Health } from '../types'

export function useHealth() {
  const [health, setHealth] = useState<Health | null>(null)
  useEffect(() => { api<Health>('/health').then(setHealth).catch(() => setHealth(null)) }, [])
  return health
}
