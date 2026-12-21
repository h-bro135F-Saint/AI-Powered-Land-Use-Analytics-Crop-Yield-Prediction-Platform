import { FileDown, LocateFixed, MapPin, Pencil, Search, Share2, Trash, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Badge, Button, Card, Field, Input, Notice, Select } from '../components/ui'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { NOTE_KINDS, cachedFarms, notesCsv, rememberFarms, today, useNotes } from '../pwa/notes'
import { usePwa } from '../pwa/pwa'
import { api } from '../services/api'

const KIND_TONE = { observation: 'gray', irrigation: 'green', fertilizer: 'lime', pest: 'red', planting: 'amber', harvest: 'orange', other: 'gray' }
const blank = () => ({ id: null, farm_id: '', kind: 'observation', date: today(), text: '', lat: null, lon: null })
const textareaCls = 'w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-forest-600 focus:outline-none focus:ring-2 focus:ring-forest-200'

export default function FieldNotes() {
  const { user } = useAuth()
  const { t, date } = useI18n()
  const { online } = usePwa()
  const uid = user?.id
  const { notes, save, remove, saveError } = useNotes(uid)
  const [farms, setFarms] = useState(() => cachedFarms(uid))
  const [form, setForm] = useState(blank)
  const [locating, setLocating] = useState(false)
  const [locError, setLocError] = useState(null)
  const [filterFarm, setFilterFarm] = useState('')
  const [query, setQuery] = useState('')
  const [confirmId, setConfirmId] = useState(null)
  const [saved, setSaved] = useState(false)
  const textRef = useRef(null)

  // Refresh the farm list when online, and remember it for offline use.
  useEffect(() => {
    if (!uid || !online) return
    api.get('/api/farms').then(({ data }) => { setFarms(data); rememberFarms(uid, data) }).catch(() => {})
  }, [uid, online])

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))
  const farmName = (id) => farms.find((f) => String(f.id) === String(id))?.farm_name || ''

  const locate = () => {
    if (!navigator.geolocation) return setLocError(t('locUnavailable'))
    setLocating(true)
    setLocError(null)
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setForm((f) => ({ ...f, lat: +p.coords.latitude.toFixed(5), lon: +p.coords.longitude.toFixed(5) }))
        setLocating(false)
      },
      (e) => { setLocError(e.code === 1 ? t('locDenied') : t('locUnavailable')); setLocating(false) },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 },
    )
  }

  const submit = (e) => {
    e.preventDefault()
    if (!form.text.trim()) { textRef.current?.focus(); return }
    const note = { ...form, text: form.text.trim(), farm_id: form.farm_id || null, farm_name: form.farm_id ? farmName(form.farm_id) : null }
    if (!note.id) delete note.id
    if (save(note)) {
      setForm(blank())
      setSaved(true)
      setTimeout(() => setSaved(false), 2500)
    }
  }

  const edit = (n) => {
    setForm({ id: n.id, farm_id: n.farm_id ?? '', kind: n.kind, date: n.date, text: n.text, lat: n.lat ?? null, lon: n.lon ?? null })
    window.scrollTo({ top: 0, behavior: 'smooth' })
    setTimeout(() => textRef.current?.focus(), 300)
  }

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase()
    return notes
      .filter((n) => !filterFarm || String(n.farm_id ?? '') === filterFarm || (filterFarm === 'none' && !n.farm_id))
      .filter((n) => !q || `${n.text} ${n.farm_name || ''} ${t(`nk_${n.kind}`)}`.toLowerCase().includes(q))
      .sort((a, b) => (b.date || '').localeCompare(a.date || '') || (b.created_at || '').localeCompare(a.created_at || ''))
  }, [notes, filterFarm, query, t])

  const exportCsv = () => {
    const blob = new Blob([notesCsv(shown, t)], { type: 'text/csv;charset=utf-8' })
    const href = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = href
    a.download = `terrayeld-field-notes-${today()}.csv`
    a.click()
    URL.revokeObjectURL(href)
  }

  const shareText = (n) => [`${n.date} · ${t(`nk_${n.kind}`)}${n.farm_name ? ` · ${n.farm_name}` : ''}`, n.text, n.lat != null ? `${n.lat}, ${n.lon}` : null].filter(Boolean).join('\n')
  const share = (n) => navigator.share?.({ title: t('notes'), text: shareText(n) }).catch(() => {})

  const farmOptions = [{ value: '', label: t('noFarm') }, ...farms.map((f) => ({ value: String(f.id), label: f.farm_name }))]

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">{t('notes')}</h1>
        <p className="mt-1 text-sm text-gray-600">{t('notesIntro')}</p>
      </div>
      {saveError && <Notice kind="error">{t('notesSaveError')}</Notice>}

      <Card title={form.id ? t('editNote') : t('newNote')}>
        <form onSubmit={submit} className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label={t('noteKind')}>
              <Select value={form.kind} onChange={set('kind')} options={NOTE_KINDS.map((k) => ({ value: k, label: t(`nk_${k}`) }))} />
            </Field>
            <Field label={t('farm')}>
              <Select value={String(form.farm_id ?? '')} onChange={set('farm_id')} options={farmOptions} />
            </Field>
            <Field label={t('noteDate')}>
              <Input type="date" value={form.date} onChange={set('date')} max={today()} required />
            </Field>
          </div>
          <Field label={t('noteText')}>
            <textarea ref={textRef} value={form.text} onChange={set('text')} rows={4} maxLength={4000} className={textareaCls} placeholder={t('notePlaceholder')} />
          </Field>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            {form.lat != null ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-forest-50 px-3 py-1 text-forest-900">
                <MapPin size={14} /> <bdi dir="ltr">{form.lat}, {form.lon}</bdi>
                <button type="button" onClick={() => setForm((f) => ({ ...f, lat: null, lon: null }))} aria-label={t('removeLocation')} className="ms-1 text-forest-700"><X size={14} /></button>
              </span>
            ) : (
              <Button type="button" variant="secondary" onClick={locate} loading={locating}>{!locating && <LocateFixed size={16} />} {t('addLocation')}</Button>
            )}
            {locError && <span className="text-red-700">{locError}</span>}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit">{form.id ? t('saveChanges') : t('saveNote')}</Button>
            {form.id && <Button type="button" variant="ghost" onClick={() => setForm(blank())}>{t('cancel')}</Button>}
            {saved && <span role="status" className="text-sm text-forest-800">{t('noteSaved')}</span>}
          </div>
        </form>
      </Card>

      <Card
        title={t('yourNotes', { n: notes.length })}
        actions={notes.length > 0 && <Button variant="secondary" onClick={exportCsv} className="px-3 py-1.5"><FileDown size={16} /> {t('exportCsv')}</Button>}
      >
        {notes.length === 0 ? (
          <p className="text-sm text-gray-500">{t('noNotes')}</p>
        ) : (
          <>
            <div className="mb-4 grid gap-2 sm:grid-cols-2">
              <div className="relative">
                <Search size={16} className="pointer-events-none absolute start-3 top-2.5 text-gray-400" />
                <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t('searchNotes')} className={`${textareaCls} ps-9`} />
              </div>
              <Select value={filterFarm} onChange={(e) => setFilterFarm(e.target.value)} options={[{ value: '', label: t('allFarms') }, { value: 'none', label: t('noFarm') }, ...farms.map((f) => ({ value: String(f.id), label: f.farm_name }))]} />
            </div>
            {shown.length === 0 && <p className="text-sm text-gray-500">{t('noMatches')}</p>}
            <ul className="divide-y divide-gray-100">
              {shown.map((n) => (
                <li key={n.id} className="py-3">
                  <div className="flex flex-wrap items-center gap-2 text-xs text-gray-500">
                    <span className="font-medium text-gray-700">{date(`${n.date}T12:00:00`)}</span>
                    <Badge tone={KIND_TONE[n.kind] || 'gray'}>{t(`nk_${n.kind}`)}</Badge>
                    {n.farm_name && <span><bdi>{n.farm_name}</bdi></span>}
                  </div>
                  <p className="mt-1 whitespace-pre-wrap text-sm text-gray-800"><bdi>{n.text}</bdi></p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs">
                    {n.lat != null && (
                      <a className="inline-flex items-center gap-1 text-forest-800 underline" href={`https://www.openstreetmap.org/?mlat=${n.lat}&mlon=${n.lon}#map=15/${n.lat}/${n.lon}`} target="_blank" rel="noreferrer">
                        <MapPin size={13} /> <bdi dir="ltr">{n.lat}, {n.lon}</bdi>
                      </a>
                    )}
                    <button onClick={() => edit(n)} className="inline-flex items-center gap-1 text-gray-600 hover:text-gray-900"><Pencil size={13} /> {t('edit')}</button>
                    {navigator.share && <button onClick={() => share(n)} className="inline-flex items-center gap-1 text-gray-600 hover:text-gray-900"><Share2 size={13} /> {t('share')}</button>}
                    {confirmId === n.id ? (
                      <span className="inline-flex items-center gap-2">
                        {t('deleteNoteQ')}
                        <button onClick={() => { remove(n.id); setConfirmId(null); if (form.id === n.id) setForm(blank()) }} className="font-medium text-red-700">{t('yesDelete')}</button>
                        <button onClick={() => setConfirmId(null)} className="text-gray-600">{t('cancel')}</button>
                      </span>
                    ) : (
                      <button onClick={() => setConfirmId(n.id)} className="inline-flex items-center gap-1 text-gray-600 hover:text-red-700"><Trash size={13} /> {t('delete')}</button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>
      <p className="text-xs text-gray-500">{t('notesDeviceOnly')}</p>
    </div>
  )
}
