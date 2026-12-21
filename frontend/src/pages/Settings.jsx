import { InstallButton } from '../components/Pwa'
import { Card, Field, Input, Select } from '../components/ui'
import { usePwa } from '../pwa/pwa'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'

export default function Settings() {
  const { user } = useAuth()
  const { t, lang, setLang, date } = useI18n()
  const { installed, installEvent, isIos } = usePwa()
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
      <Card title={t('appCard')}>
        <p className="text-sm text-gray-600">{installed ? t('appInstalled') : installEvent || isIos ? t('appNotInstalled') : t('appNoPrompt')}</p>
        {!installed && <div className="mt-3"><InstallButton className="inline-flex items-center gap-2 rounded-lg bg-forest-800 px-4 py-2 text-sm font-medium text-white hover:bg-forest-900" /></div>}
      </Card>
      <Card title={t('subscription')}>
        <p className="text-sm text-gray-600">{t('subscriptionText')}</p>
      </Card>
    </div>
  )
}
