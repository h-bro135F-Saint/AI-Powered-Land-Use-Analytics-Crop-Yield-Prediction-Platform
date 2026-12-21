import { Download, Star } from 'lucide-react'
import { useState } from 'react'
import { Navigate } from 'react-router-dom'
import { Badge, Button, Card, Notice, Stat } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { api, download, errorMessage } from '../services/api'

const TONE = { new: 'amber', read: 'gray', done: 'green' }
const FILTERS = ['', 'new', 'read', 'done']

// Feedback inbox for admins (role "admin" or an email in TY_ADMIN_EMAILS).
export default function FeedbackInbox() {
  const { user } = useAuth()
  const { t, date } = useI18n()
  const [status, setStatus] = useState('')
  const list = useApi(`/api/feedback${status ? `?status=${status}` : ''}`, [status])
  const summary = useApi('/api/feedback/summary')
  const [err, setErr] = useState(null)

  if (user && !user.is_admin) return <Navigate to="/app" replace />

  const mark = async (id, s) => {
    try {
      await api.patch(`/api/feedback/${id}`, { status: s })
      list.reload()
      summary.reload()
    } catch (e) {
      setErr(errorMessage(e, t))
    }
  }

  const s = summary.data
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{t('fbInbox')}</h1>
          <p className="mt-1 text-sm text-gray-500">{t('fbInboxHint')}</p>
        </div>
        <Button variant="secondary" onClick={() => download('/api/feedback/export.csv', 'terrayeld-feedback.csv').catch((e) => setErr(errorMessage(e, t)))}>
          <Download size={16} /> {t('fbDownloadCsv')}
        </Button>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label={t('fbTotal')} value={s?.total} />
        <Stat label={t('fbNew')} value={s?.new} />
        <Stat label={t('fbAvg')} value={s?.avg_rating != null ? `${s.avg_rating} / 5` : null} icon={Star} />
      </div>
      {(err || list.error) && <Notice kind="error">{err || list.error}</Notice>}
      <Card
        actions={
          <div className="flex gap-1">
            {FILTERS.map((f) => (
              <button key={f || 'all'} onClick={() => setStatus(f)}
                className={`rounded-md px-2.5 py-1 text-sm ${status === f ? 'bg-forest-800 text-white' : 'text-gray-600 hover:bg-gray-100'}`}>
                {f ? t(`fbStatus_${f}`) : t('fbAll')}
              </button>
            ))}
          </div>
        }
        title={t('feedback')}
      >
        {list.loading && !list.data ? (
          <p className="text-sm text-gray-500">{t('loading')}</p>
        ) : !list.data?.length ? (
          <p className="text-sm text-gray-500">{t('fbEmpty')}</p>
        ) : (
          <ul className="divide-y divide-gray-100">
            {list.data.map((f) => (
              <li key={f.id} className="space-y-2 py-4">
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <Badge tone={TONE[f.status]}>{t(`fbStatus_${f.status}`)}</Badge>
                  <Badge tone="gray">{t(`fb_${f.category}`)}</Badge>
                  {f.rating && (
                    <span className="flex items-center gap-0.5 text-amber-500" dir="ltr" aria-label={t('fbStar', { n: f.rating })}>
                      {Array.from({ length: f.rating }, (_, i) => <Star key={i} size={14} className="fill-amber-400" />)}
                    </span>
                  )}
                  <span className="text-gray-500">{date(f.created_at, true)}</span>
                </div>
                <p className="whitespace-pre-wrap text-gray-900" dir="auto">{f.message}</p>
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-500">
                  <span>{t('fbFrom')}: <bdi dir="ltr">{f.user_email || t('fbVisitor')}</bdi>{f.user_role ? ` · ${t(f.user_role)}` : ''}</span>
                  {f.contact && <span>{t('fbContact')}: <bdi dir="ltr">{f.contact}</bdi></span>}
                  {f.page && <span>{t('fbPage')}: <bdi dir="ltr">{f.page}</bdi></span>}
                  {f.lang && <span>{f.lang === 'ar' ? 'العربية' : 'English'}</span>}
                </div>
                <div className="flex gap-2">
                  {f.status === 'new' && <Button variant="ghost" className="!px-2 !py-1" onClick={() => mark(f.id, 'read')}>{t('fbMarkRead')}</Button>}
                  {f.status !== 'done' && <Button variant="ghost" className="!px-2 !py-1" onClick={() => mark(f.id, 'done')}>{t('fbMarkDone')}</Button>}
                  {f.status === 'done' && <Button variant="ghost" className="!px-2 !py-1" onClick={() => mark(f.id, 'new')}>{t('fbReopen')}</Button>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  )
}
