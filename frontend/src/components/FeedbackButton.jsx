import { CheckCircle2, MessageSquarePlus, Star, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { useI18n } from '../hooks/useI18n'
import { api, errorMessage } from '../services/api'
import { Button, Field, Input, Notice, Select } from './ui'

const CATEGORIES = ['idea', 'bug', 'accuracy', 'other']
const EMPTY = { rating: null, category: 'idea', message: '', contact: '', website: '' }

// Floating "Feedback" button shown on every page. Works with or without an
// account; a logged-in user's message is linked to their account.
export default function FeedbackButton() {
  const { t, lang } = useI18n()
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const [form, setForm] = useState(EMPTY)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [sent, setSent] = useState(false)
  const textRef = useRef(null)

  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  const show = () => { setOpen(true); setSent(false); setError(null) }
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))

  const submit = async (e) => {
    e.preventDefault()
    if (form.message.trim().length < 3) { setError(t('fbTooShort')); textRef.current?.focus(); return }
    setBusy(true)
    setError(null)
    try {
      await api.post('/api/feedback', { ...form, contact: form.contact || null, website: form.website || null, page: pathname, lang })
      setSent(true)
      setForm(EMPTY)
    } catch (err) {
      setError(errorMessage(err, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <button
        onClick={show}
        className="fixed bottom-[max(1rem,env(safe-area-inset-bottom))] end-4 z-30 flex items-center gap-2 rounded-full bg-forest-800 px-4 py-2.5 text-sm font-medium text-white shadow-lg hover:bg-forest-900 print:hidden"
      >
        <MessageSquarePlus size={18} /> {t('feedback')}
      </button>
      {open && (
        <div className="fixed inset-0 z-40 flex items-end justify-center bg-black/40 p-0 sm:items-center sm:p-4" onClick={() => setOpen(false)}>
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="fb-title"
            className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-5 shadow-xl sm:rounded-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-start justify-between gap-3">
              <div>
                <h2 id="fb-title" className="text-lg font-semibold text-gray-900">{t('feedbackTitle')}</h2>
                <p className="mt-0.5 text-sm text-gray-500">{t('feedbackIntro')}</p>
              </div>
              <button onClick={() => setOpen(false)} aria-label={t('fbClose')} className="text-gray-500 hover:text-gray-800"><X /></button>
            </div>
            {sent ? (
              <div className="space-y-4 py-4 text-center">
                <CheckCircle2 size={40} className="mx-auto text-forest-700" />
                <p className="font-medium text-gray-900">{t('fbThanks')}</p>
                <Button variant="secondary" onClick={() => setOpen(false)}>{t('fbClose')}</Button>
              </div>
            ) : (
              <form onSubmit={submit} className="space-y-4">
                <div>
                  <span className="mb-1 block text-sm font-medium text-gray-700">{t('fbRating')}</span>
                  <div className="flex gap-1" dir="ltr" role="radiogroup" aria-label={t('fbRating')}>
                    {[1, 2, 3, 4, 5].map((n) => (
                      <button
                        type="button"
                        key={n}
                        role="radio"
                        aria-checked={form.rating === n}
                        aria-label={t('fbStar', { n })}
                        onClick={() => setForm((f) => ({ ...f, rating: f.rating === n ? null : n }))}
                        className="rounded p-1 hover:bg-amber-50"
                      >
                        <Star size={28} className={form.rating >= n ? 'fill-amber-400 text-amber-400' : 'text-gray-300'} />
                      </button>
                    ))}
                  </div>
                </div>
                <Field label={t('fbCategory')}>
                  <Select value={form.category} onChange={set('category')} options={CATEGORIES.map((c) => ({ value: c, label: t(`fb_${c}`) }))} />
                </Field>
                <Field label={t('fbMessage')} hint={t('fbMessageHint')}>
                  <textarea
                    ref={textRef}
                    rows={4}
                    maxLength={2000}
                    value={form.message}
                    onChange={set('message')}
                    dir="auto"
                    className="w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-forest-600 focus:outline-none focus:ring-2 focus:ring-forest-200"
                  />
                </Field>
                <Field label={t('fbContact')} hint={t('fbContactHint')}>
                  <Input value={form.contact} onChange={set('contact')} maxLength={150} dir="ltr" autoComplete="email" />
                </Field>
                {/* Honeypot for bots: hidden from people and screen readers. */}
                <input type="text" name="website" value={form.website} onChange={set('website')} tabIndex={-1} autoComplete="off" aria-hidden="true" className="hidden" />
                {error && <Notice kind="error">{error}</Notice>}
                <p className="text-xs text-gray-500">{t('fbPrivacy')}</p>
                <div className="flex justify-end gap-2">
                  <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t('fbClose')}</Button>
                  <Button type="submit" loading={busy}>{t('fbSend')}</Button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </>
  )
}
