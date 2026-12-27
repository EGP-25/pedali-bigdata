import { useCallback, useEffect, useRef, useState } from 'react'

export type Row = Record<string, any>

export const cityStyle: Record<string, { code: string; color: string }> = {
  Casablanca: { code: 'CAS', color: '#387953' },
  Rabat: { code: 'RAB', color: '#6a9e66' },
  Marrakech: { code: 'RAK', color: '#a2ba66' },
  Tanger: { code: 'TNG', color: '#c5d382' },
}

export const vehicleLabels: Record<string, string> = {
  BIKE: 'Vélo',
  EBIKE: 'Vélo électrique',
  SCOOTER: 'Trottinette',
}

export const list = (value: any): Row[] => Array.isArray(value) ? value : []

export function fmt(n: any, digits = 0): string {
  if (n === undefined || n === null || !Number.isFinite(Number(n))) return '—'
  return Number(n).toLocaleString('fr-FR', { maximumFractionDigits: digits })
}

export function volume(bytes: any): string {
  if (bytes == null) return '—'
  const n = Number(bytes)
  if (n >= 1024 ** 3) return `${fmt(n / 1024 ** 3, 2)} Gio`
  if (n >= 1024 ** 2) return `${fmt(n / 1024 ** 2, 2)} Mio`
  return `${fmt(n / 1024, 1)} Kio`
}

export function dateTime(value?: string): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('fr-FR', { timeZone: 'Africa/Casablanca', dateStyle: 'short', timeStyle: 'short' })
}

async function get(url: string) {
  const response = await fetch(url, { cache: 'no-store' })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Erreur ${response.status}`)
  return body
}

export function usePedaliData() {
  const [snapshot, setSnapshot] = useState<Row | null>(null)
  const [lake, setLake] = useState<Row | null>(null)
  const [snapshotError, setSnapshotError] = useState('')
  const [lakeError, setLakeError] = useState('')
  const [busy, setBusy] = useState(true)
  const pending = useRef(false)
  const mounted = useRef(true)

  const refresh = useCallback(async () => {
    if (pending.current) return
    pending.current = true
    setBusy(true)
    const message = (error: any) => error instanceof Error ? error.message : 'Chargement impossible'
    await Promise.all([
      get('/api/snapshot')
        .then(data => { if (mounted.current) { setSnapshot(data); setSnapshotError('') } })
        .catch(error => { if (mounted.current) setSnapshotError(message(error)) }),
      get('/api/lake')
        .then(data => { if (mounted.current) { setLake(data); setLakeError('') } })
        .catch(error => { if (mounted.current) setLakeError(message(error)) }),
    ])
    pending.current = false
    if (mounted.current) setBusy(false)
  }, [])

  useEffect(() => {
    mounted.current = true
    refresh()
    const timer = window.setInterval(refresh, 20000)
    return () => { mounted.current = false; window.clearInterval(timer) }
  }, [refresh])

  return { snapshot, lake, snapshotError, lakeError, busy, refresh }
}

export type PedaliData = ReturnType<typeof usePedaliData>
