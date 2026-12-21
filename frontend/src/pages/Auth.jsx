import { Leaf } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button, Field, Input, Notice, Select } from '../components/ui'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { errorMessage } from '../services/api'

// Shared public demo account (sample farms and analyses), listed in the user guide.
const DEMO = { email: 'demo.farmer@terrayeld.app', password: 'TerraDemo2026' }

export default function Auth({ mode }) {
  const { login, register } = useAuth()
  const { t, lang, setLang } = useI18n()
  const nav = useNavigate()
  const [form, setForm] = useState({ email: '', password: '', full_name: '', role: 'farmer' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e, demo) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      if (demo) await login(DEMO.email, DEMO.password)
      else if (mode === 'register') await register(form)
      else await login(form.email, form.password)
      nav('/app')
    } catch (err) {
      setError(errorMessage(err, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center bg-forest-50 p-4">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-2xl bg-white p-8 shadow">
        <div className="flex items-center justify-between gap-2">
          <Link to="/" className="flex items-center gap-2 text-lg font-semibold text-forest-900"><Leaf className="text-forest-600" /> {t('brand')}</Link>
          <button type="button" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} className="text-sm text-gray-600 hover:text-gray-900">{lang === 'en' ? 'العربية' : 'English'}</button>
        </div>
        <h1 className="text-xl font-semibold">{mode === 'register' ? t('register') : t('login')}</h1>
        {error && <Notice kind="error">{error}</Notice>}
        {mode === 'register' && (
          <>
            <Field label={t('fullName')}><Input value={form.full_name} onChange={set('full_name')} /></Field>
            <Field label={t('role')}>
              <Select value={form.role} onChange={set('role')} options={['farmer', 'consultant', 'researcher'].map((value) => ({ value, label: t(value) }))} />
            </Field>
          </>
        )}
        <Field label={t('email')}><Input type="email" required value={form.email} onChange={set('email')} /></Field>
        <Field label={t('password')} hint={mode === 'register' ? t('min8') : undefined}>
          <Input type="password" required minLength={mode === 'register' ? 8 : undefined} value={form.password} onChange={set('password')} />
        </Field>
        <Button type="submit" loading={busy} className="w-full">{mode === 'register' ? t('register') : t('login')}</Button>
        {mode === 'login' && (
          <div className="space-y-1">
            <Button type="button" variant="secondary" disabled={busy} className="w-full" onClick={(e) => submit(e, true)}>{t('tryDemo')}</Button>
            <p className="text-center text-xs text-gray-500">{t('demoHint')}</p>
          </div>
        )}
        <p className="text-center text-sm text-gray-600">
          {mode === 'register'
            ? <>{t('haveAccount')} <Link className="font-medium text-forest-800" to="/login">{t('login')}</Link></>
            : <>{t('noAccount')} <Link className="font-medium text-forest-800" to="/register">{t('register')}</Link></>}
        </p>
        <p className="text-center text-sm"><Link className="text-gray-600 underline hover:text-gray-900" to="/help">{t('help')}</Link></p>
      </form>
    </div>
  )
}
