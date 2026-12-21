import { ArrowRight, BarChart3, Droplets, FileText, Satellite, Sprout } from 'lucide-react'
import { Link } from 'react-router-dom'
import Logo, { LogoMark } from '../components/Logo'
import { InstallButton } from '../components/Pwa'
import { useI18n } from '../hooks/useI18n'

const FEATURES = [
  [Satellite, 'f1', 'bg-sky-50 text-sky-700'],
  [Sprout, 'f2', 'bg-forest-50 text-forest-700'],
  [BarChart3, 'f3', 'bg-amber-50 text-earth-700'],
  [Droplets, 'f4', 'bg-cyan-50 text-cyan-700'],
  [FileText, 'f5', 'bg-gray-100 text-gray-700'],
]
const STATS = [['13', 'statRegions'], ['11', 'statCrops'], ['5', 'statTools'], ['EN · ع', 'statLangs']]
const STEPS = ['s1', 's2', 's3']
const QUESTIONS = ['q1', 'q2', 'q3', 'q4', 'q5']
const SOURCES = ['Sentinel-2', 'NASA POWER', 'FAOSTAT', 'GASTAT', 'SoilGrids', 'Copernicus DEM', 'FAO-56']

export default function Landing() {
  const { t, lang, setLang } = useI18n()
  const otherLang = lang === 'en' ? 'العربية' : 'English'
  return (
    <div className="min-h-full bg-white">
      <header className="sticky top-0 z-10 border-b border-gray-100 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
          <Link to="/"><Logo size={34} /></Link>
          <nav className="flex items-center gap-4 whitespace-nowrap text-sm sm:gap-5">
            <a href="#how" className="hidden text-gray-600 hover:text-forest-800 sm:inline">{t('howItWorks')}</a>
            <Link to="/help" className="hidden text-gray-600 hover:text-forest-800 sm:inline">{t('help')}</Link>
            <button onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} className="text-gray-600 hover:text-forest-800" lang={lang === 'en' ? 'ar' : 'en'}>{otherLang}</button>
            <Link to="/login" className="text-gray-700 hover:text-forest-800">{t('login')}</Link>
            <Link to="/register" className="hidden rounded-lg bg-forest-800 px-4 py-2 font-medium text-white hover:bg-forest-900 sm:inline-block">{t('register')}</Link>
          </nav>
        </div>
      </header>

      <main>
        <section className="relative overflow-hidden bg-gradient-to-b from-forest-50 via-white to-white">
          <svg className="pointer-events-none absolute inset-x-0 bottom-0 h-40 w-full text-earth-100" viewBox="0 0 1200 160" preserveAspectRatio="none" aria-hidden="true">
            <path d="M0 110 Q600 30 1200 110 V160 H0 Z" fill="currentColor" opacity=".55" />
            <path d="M0 140 Q600 70 1200 140" fill="none" stroke="#e9c46a" strokeWidth="2" opacity=".5" />
          </svg>
          <div className="relative mx-auto grid max-w-6xl items-center gap-10 px-6 pt-16 pb-24 md:grid-cols-2 md:pt-20">
            <div>
              <p className="mb-4 inline-flex items-center gap-2 rounded-full bg-forest-100 px-3 py-1 text-sm font-medium text-forest-800">
                <span className="h-2 w-2 rounded-full bg-forest-600" />{t('landingKicker')}
              </p>
              <h1 className="text-4xl font-bold leading-tight tracking-tight text-forest-900 md:text-5xl">{t('heroTitle')}</h1>
              <p className="mt-5 text-lg leading-relaxed text-gray-600">{t('heroText')}</p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link to="/register" className="inline-flex items-center gap-2 rounded-lg bg-forest-800 px-5 py-3 font-medium text-white shadow-sm hover:bg-forest-900">
                  {t('getStarted')} <ArrowRight size={18} className="rtl:rotate-180" />
                </Link>
                <Link to="/login" className="rounded-lg border border-forest-700 bg-white px-5 py-3 font-medium text-forest-800 hover:bg-forest-50">{t('tryDemo')}</Link>
                <InstallButton label={t('installHero')} className="inline-flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-5 py-3 font-medium text-gray-800 hover:bg-gray-50" />
              </div>
            </div>
            <div className="rounded-2xl border border-forest-100 bg-white/95 p-6 shadow-lg shadow-forest-900/5">
              <div className="flex items-center gap-3">
                <LogoMark size={36} />
                <p className="font-semibold text-forest-900">{t('fiveQuestions')}</p>
              </div>
              <ol className="mt-5 space-y-3 text-gray-800">
                {QUESTIONS.map((q, i) => (
                  <li key={q} className="flex gap-3"><span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-forest-100 text-sm font-semibold text-forest-800">{i + 1}</span>{t(q)}</li>
                ))}
              </ol>
            </div>
          </div>
        </section>

        <section className="border-y border-gray-100 bg-white">
          <div className="mx-auto grid max-w-6xl grid-cols-2 gap-6 px-6 py-8 md:grid-cols-4">
            {STATS.map(([n, k]) => (
              <div key={k} className="text-center">
                <p className="text-3xl font-bold text-forest-800" dir="ltr">{n}</p>
                <p className="mt-1 text-sm text-gray-600">{t(k)}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-6 py-16">
          <h2 className="text-2xl font-semibold text-forest-900 md:text-3xl">{t('whatsIn')}</h2>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(([Icon, k, tone]) => (
              <div key={k} className="rounded-xl border border-gray-200 p-5 transition hover:border-forest-200 hover:shadow-sm">
                <span className={`inline-flex h-10 w-10 items-center justify-center rounded-lg ${tone}`}><Icon size={20} /></span>
                <h3 className="mt-3 font-semibold">{t(`${k}t`)}</h3>
                <p className="mt-1 text-sm leading-relaxed text-gray-600">{t(k)}</p>
              </div>
            ))}
          </div>
        </section>

        <section id="how" className="scroll-mt-16 bg-earth-100/60">
          <div className="mx-auto max-w-6xl px-6 py-16">
            <h2 className="text-2xl font-semibold text-forest-900 md:text-3xl">{t('howItWorks')}</h2>
            <div className="mt-8 grid gap-6 md:grid-cols-3">
              {STEPS.map((k, i) => (
                <div key={k} className="rounded-xl bg-white/70 p-5">
                  <div className="text-3xl font-bold text-earth-500">{i + 1}</div>
                  <h3 className="mt-1 font-semibold">{t(`${k}t`)}</h3>
                  <p className="mt-1 text-sm text-gray-700">{t(k)}</p>
                </div>
              ))}
            </div>
            <p className="mt-10 max-w-3xl text-sm leading-relaxed text-gray-600">{t('openData')}</p>
          </div>
        </section>

        <section className="bg-forest-900">
          <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-6 py-14 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-2xl font-semibold text-white md:text-3xl">{t('ctaTitle')}</h2>
              <p className="mt-2 max-w-xl text-forest-100">{t('ctaText')}</p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link to="/register" className="rounded-lg bg-amber-400 px-5 py-3 font-semibold text-forest-900 hover:bg-amber-300">{t('getStarted')}</Link>
              <Link to="/login" className="rounded-lg border border-forest-200/60 px-5 py-3 font-medium text-white hover:bg-white/10">{t('tryDemo')}</Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="bg-white">
        <div className="mx-auto grid max-w-6xl gap-8 px-6 pt-12 pb-24 text-sm md:grid-cols-[2fr_1fr_1fr]">
          <div>
            <Logo size={30} />
            <p className="mt-3 max-w-sm text-gray-600">{t('footerTagline')}</p>
          </div>
          <div>
            <h3 className="font-semibold text-gray-900">{t('footerProduct')}</h3>
            <ul className="mt-3 space-y-2 text-gray-600">
              <li><Link to="/help" className="hover:text-forest-800">{t('help')}</Link></li>
              <li><Link to="/login" className="hover:text-forest-800">{t('login')}</Link></li>
              <li><Link to="/register" className="hover:text-forest-800">{t('register')}</Link></li>
            </ul>
          </div>
          <div>
            <h3 className="font-semibold text-gray-900">{t('footerData')}</h3>
            <ul className="mt-3 flex flex-wrap gap-2" dir="ltr">
              {SOURCES.map((s) => <li key={s} className="rounded-full bg-gray-100 px-2.5 py-1 text-xs text-gray-700">{s}</li>)}
            </ul>
          </div>
          <p className="text-xs text-gray-500 md:col-span-3">© {new Date().getFullYear()} {t('brand')} · {t('disclaimer')}</p>
        </div>
      </footer>
    </div>
  )
}
