import { Card, Field, Input, Select } from '../components/ui'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'

export default function Settings() {
  const { user } = useAuth()
  const { t, lang, setLang, date } = useI18n()
  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold">{t('settings')}</h1>
      <Card title={t('profile')}>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t('fullName')}><Input value={user?.full_name || ''} readOnly /></Field>
          <Field label={t('email')}><Input value={user?.email || ''} readOnly dir="ltr" /></Field>
          <Field label={t('role')}><Input value={user?.role ? t(user.role) : ''} readOnly /></Field>
          <Field label={t('memberSince')}><Input value={user ? date(user.created_at) : ''} readOnly /></Field>
        </div>
      </Card>
      <Card title={t('language')}>
        <Select value={lang} onChange={(e) => setLang(e.target.value)} options={[{ value: 'en', label: 'English' }, { value: 'ar', label: 'العربية' }]} />
      </Card>
      <Card title={t('subscription')}>
        <p className="text-sm text-gray-600">{t('subscriptionText')}</p>
      </Card>
    </div>
  )
}
