// Field notes, kept on the device (localStorage) per account, so they work with
// no connection. Nothing here is sent to the server.
import { useCallback, useEffect, useState } from 'react'

export const NOTE_KINDS = ['observation', 'irrigation', 'fertilizer', 'pest', 'planting', 'harvest', 'other']

const notesKey = (uid) => `ty_notes_${uid}`
const farmsKey = (uid) => `ty_farms_${uid}`

const read = (key, fallback) => {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback } catch { return fallback }
}

export const newId = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`)

// Today's date as YYYY-MM-DD in the phone's own time zone.
export const today = () => {
  const d = new Date()
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

export function useNotes(uid) {
  const [notes, setNotes] = useState(() => (uid ? read(notesKey(uid), []) : []))
  const [saveError, setSaveError] = useState(false)

  useEffect(() => { setNotes(uid ? read(notesKey(uid), []) : []) }, [uid])

  // Another tab or window of the app changed the notes.
  useEffect(() => {
    const onStorage = (e) => e.key === notesKey(uid) && setNotes(read(notesKey(uid), []))
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [uid])

  const persist = useCallback((next) => {
    try {
      localStorage.setItem(notesKey(uid), JSON.stringify(next))
      setSaveError(false)
      setNotes(next)
      return true
    } catch {
      setSaveError(true) // storage full or blocked (private browsing)
      return false
    }
  }, [uid])

  const save = useCallback((note) => {
    const now = new Date().toISOString()
    const current = read(notesKey(uid), [])
    const exists = current.some((n) => n.id === note.id)
    const next = exists
      ? current.map((n) => (n.id === note.id ? { ...n, ...note, updated_at: now } : n))
      : [{ ...note, id: newId(), created_at: now, updated_at: now }, ...current]
    return persist(next)
  }, [uid, persist])

  const remove = useCallback((id) => persist(read(notesKey(uid), []).filter((n) => n.id !== id)), [uid, persist])

  return { notes, save, remove, saveError }
}

// The account's farms, remembered from the last time they loaded online.
export const cachedFarms = (uid) => (uid ? read(farmsKey(uid), []) : [])
export const rememberFarms = (uid, farms) => {
  try { localStorage.setItem(farmsKey(uid), JSON.stringify(farms.map((f) => ({ id: f.id, farm_name: f.farm_name })))) } catch { /* full */ }
}

// Notes as a CSV file that opens in Excel with Arabic intact (UTF-8 with BOM).
export function notesCsv(notes, t) {
  const cell = (v) => {
    const s = v == null ? '' : String(v)
    return /[",\n\r]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s
  }
  const head = [t('noteDate'), t('noteKind'), t('farm'), t('noteText'), t('latitude'), t('longitude')]
  const rows = notes.map((n) => [n.date, t(`nk_${n.kind}`), n.farm_name || '', n.text, n.lat ?? '', n.lon ?? ''])
  return `\uFEFF${[head, ...rows].map((r) => r.map(cell).join(',')).join('\r\n')}\r\n`
}
