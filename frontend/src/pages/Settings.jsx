import { Card, Field, Input, Select } from '../components/ui'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'

export default function Settings() {
  const { user } = useAuth()
  const { t, lang, setLang } = useI18n()
  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold">{t('settings')}</h1>
      <Card title="Profile">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label={t('fullName')}><Input value={user?.full_name || ''} readOnly /></Field>
          <Field label={t('email')}><Input value={user?.email || ''} readOnly /></Field>
          <Field label="Role"><Input value={user?.role || ''} readOnly /></Field>
          <Field label="Member since"><Input value={user ? new Date(user.created_at).toLocaleDateString() : ''} readOnly /></Field>
        </div>
      </Card>
      <Card title={t('language')}>
        <Select value={lang} onChange={(e) => setLang(e.target.value)} options={[{ value: 'en', label: 'English' }, { value: 'ar', label: 'العربية' }]} />
      </Card>
      <Card title="Subscription">
        <p className="text-sm text-gray-600">Free pilot access. Plans are not enabled during the Al-Qassim pilot.</p>
      </Card>
    </div>
  )
}
