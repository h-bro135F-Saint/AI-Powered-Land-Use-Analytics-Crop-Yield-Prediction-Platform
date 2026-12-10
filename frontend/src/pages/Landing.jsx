import { BarChart3, Droplets, FileText, Leaf, Satellite, Sprout } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useI18n } from '../hooks/useI18n'

const FEATURES = [
  [Satellite, 'Land analysis', 'Sentinel-2 vegetation, water and bare-ground shares around any point, with a map overlay.'],
  [Sprout, 'Crop recommendation', 'Ranks wheat, barley, dates, tomatoes, potatoes, onions and alfalfa on salinity, temperature, pH and water.'],
  [BarChart3, 'Yield prediction', 'Season-level yield expectations with an uncertainty range, trained on FAOSTAT and NASA POWER data.'],
  [Droplets, 'Water requirement', 'FAO-56 Penman-Monteith crop water use, daily and seasonal, in mm and m³ per hectare.'],
  [FileText, 'Reports', 'Download any analysis as PDF, or several together as an Excel workbook.'],
]

const STEPS = [
  ['Pick a location', 'Click your land on the satellite map or type its coordinates.'],
  ['Add what you know', 'Soil test values, water you can supply, irrigation method.'],
  ['Get answers with ranges', 'Suitability, water need and yield, each with its assumptions and limits shown.'],
]

export default function Landing() {
  const { t, lang, setLang } = useI18n()
  return (
    <div className="min-h-full bg-white">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2 text-lg font-semibold text-forest-900"><Leaf className="text-forest-600" /> {t('brand')}</div>
        <div className="flex items-center gap-4 text-sm">
          <button onClick={() => setLang(lang === 'en' ? 'ar' : 'en')} className="text-gray-600">{lang === 'en' ? 'العربية' : 'English'}</button>
          <Link to="/login" className="text-gray-700 hover:text-forest-800">{t('login')}</Link>
          <Link to="/register" className="rounded-lg bg-forest-800 px-4 py-2 font-medium text-white hover:bg-forest-900">{t('register')}</Link>
        </div>
      </header>

      <section className="bg-gradient-to-b from-forest-50 to-white">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-6 py-16 md:grid-cols-2">
          <div>
            <p className="mb-3 text-sm font-medium uppercase tracking-wide text-forest-700">Saudi Arabia · Al-Qassim pilot</p>
            <h1 className="text-4xl font-bold leading-tight text-forest-900 md:text-5xl">{t('heroTitle')}</h1>
            <p className="mt-4 text-lg text-gray-600">{t('heroText')}</p>
            <div className="mt-8 flex gap-3">
              <Link to="/register" className="rounded-lg bg-forest-800 px-5 py-3 font-medium text-white hover:bg-forest-900">{t('getStarted')}</Link>
              <a href="#how" className="rounded-lg border border-gray-300 px-5 py-3 font-medium text-gray-800 hover:bg-gray-50">How it works</a>
            </div>
          </div>
          <div className="rounded-2xl border border-forest-100 bg-white p-6 shadow-sm">
            <p className="text-sm font-medium text-gray-500">Five questions it answers</p>
            <ol className="mt-3 space-y-3 text-gray-800">
              {['Is this land suitable for agriculture?', 'Which crops suit it best?', 'How much could it produce?', 'How much water will the crop need?', 'What could limit production?'].map((q, i) => (
                <li key={q} className="flex gap-3"><span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-forest-100 text-sm font-semibold text-forest-800">{i + 1}</span>{q}</li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-14">
        <h2 className="text-2xl font-semibold text-forest-900">What's in the platform</h2>
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map(([Icon, title, text]) => (
            <div key={title} className="rounded-xl border border-gray-200 p-5">
              <Icon className="text-forest-700" />
              <h3 className="mt-3 font-semibold">{title}</h3>
              <p className="mt-1 text-sm text-gray-600">{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="how" className="bg-earth-100/60">
        <div className="mx-auto max-w-6xl px-6 py-14">
          <h2 className="text-2xl font-semibold text-forest-900">How it works</h2>
          <div className="mt-6 grid gap-6 md:grid-cols-3">
            {STEPS.map(([title, text], i) => (
              <div key={title}>
                <div className="text-3xl font-bold text-earth-500">{i + 1}</div>
                <h3 className="mt-1 font-semibold">{title}</h3>
                <p className="mt-1 text-sm text-gray-700">{text}</p>
              </div>
            ))}
          </div>
          <p className="mt-10 max-w-3xl text-sm text-gray-600">
            Built on open data: NASA POWER weather, FAOSTAT production statistics and Copernicus Sentinel-2 imagery, with FAO-56 water methods.
            Results are estimates with stated uncertainty, meant to support decisions alongside soil tests and local expertise.
          </p>
        </div>
      </section>

      <footer className="mx-auto max-w-6xl px-6 py-8 text-sm text-gray-500">© {new Date().getFullYear()} TerraYeld 2</footer>
    </div>
  )
}
