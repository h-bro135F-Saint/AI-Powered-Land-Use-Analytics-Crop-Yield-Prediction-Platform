import { BarChart3, Droplets, FileText, Leaf, Satellite, Sprout } from 'lucide-react'
import { Link } from 'react-router-dom'
import { InstallButton } from '../components/Pwa'
import { useI18n } from '../hooks/useI18n'

const FEATURES = [[Satellite, 'f1'], [Sprout, 'f2'], [BarChart3, 'f3'], [Droplets, 'f4'], [FileText, 'f5']]
const STEPS = ['s1', 's2', 's3']
const QUESTIONS = ['q1', 'q2', 'q3', 'q4', 'q5']

export default function Landing() {
  const { t, lang, setLang } = useI18n()
  return (
    <div className="min-h-full bg-white">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2 text-lg font-semibold text-forest-900"><Leaf className="text-forest-600" /> {t('brand')}</div>
        <div className="flex items-center gap-3 text-sm sm:gap-4">
          <button onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} className="text-gray-600">{lang === 'en' ? 'العربية' : 'English'}</button>
          <Link to="/login" className="text-gray-700 hover:text-forest-800">{t('login')}</Link>
          <Link to="/register" className="rounded-lg bg-forest-800 px-4 py-2 font-medium text-white hover:bg-forest-900">{t('register')}</Link>
        </div>
      </header>

      <section className="bg-gradient-to-b from-forest-50 to-white">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-6 py-16 md:grid-cols-2">
          <div>
            <p className="mb-3 text-sm font-medium uppercase tracking-wide text-forest-700">{t('landingKicker')}</p>
            <h1 className="text-4xl font-bold leading-tight text-forest-900 md:text-5xl">{t('heroTitle')}</h1>
            <p className="mt-4 text-lg text-gray-600">{t('heroText')}</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/register" className="rounded-lg bg-forest-800 px-5 py-3 font-medium text-white hover:bg-forest-900">{t('getStarted')}</Link>
              <Link to="/login" className="rounded-lg border border-forest-700 px-5 py-3 font-medium text-forest-800 hover:bg-forest-50">{t('tryDemo')}</Link>
              <Link to="/help" className="rounded-lg border border-gray-300 px-5 py-3 font-medium text-gray-800 hover:bg-gray-50">{t('help')}</Link>
              <InstallButton label={t('installHero')} className="inline-flex items-center gap-2 rounded-lg border border-forest-700 bg-forest-50 px-5 py-3 font-medium text-forest-900 hover:bg-forest-100" />
            </div>
          </div>
          <div className="rounded-2xl border border-forest-100 bg-white p-6 shadow-sm">
            <p className="text-sm font-medium text-gray-500">{t('fiveQuestions')}</p>
            <ol className="mt-3 space-y-3 text-gray-800">
              {QUESTIONS.map((q, i) => (
                <li key={q} className="flex gap-3"><span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-forest-100 text-sm font-semibold text-forest-800">{i + 1}</span>{t(q)}</li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-14">
        <h2 className="text-2xl font-semibold text-forest-900">{t('whatsIn')}</h2>
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(([Icon, k]) => (
            <div key={k} className="rounded-xl border border-gray-200 p-5">
              <Icon className="text-forest-700" />
              <h3 className="mt-3 font-semibold">{t(`${k}t`)}</h3>
              <p className="mt-1 text-sm text-gray-600">{t(k)}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="how" className="bg-earth-100/60">
        <div className="mx-auto max-w-6xl px-6 py-14">
          <h2 className="text-2xl font-semibold text-forest-900">{t('howItWorks')}</h2>
          <div className="mt-6 grid gap-6 md:grid-cols-3">
            {STEPS.map((k, i) => (
              <div key={k}>
                <div className="text-3xl font-bold text-earth-500">{i + 1}</div>
                <h3 className="mt-1 font-semibold">{t(`${k}t`)}</h3>
                <p className="mt-1 text-sm text-gray-700">{t(k)}</p>
              </div>
            ))}
          </div>
          <p className="mt-10 max-w-3xl text-sm text-gray-600">
            {t('openData')}
          </p>
        </div>
      </section>

      <footer className="mx-auto max-w-6xl px-6 pt-8 pb-20 text-sm text-gray-500">© {new Date().getFullYear()} {t('brand')}</footer>
    </div>
  )
}
