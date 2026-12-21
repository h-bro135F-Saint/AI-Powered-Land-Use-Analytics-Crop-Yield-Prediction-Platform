import Logo from '../components/Logo'
import { BarChart3, BookOpen, Inbox, Droplets, FileText, LayoutDashboard, LogOut, Map, Menu, NotebookPen, Satellite, Settings, Sprout, X } from 'lucide-react'
import { Suspense, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { InstallButton } from '../components/Pwa'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'

const NAV = [
  ['/app', 'dashboard', LayoutDashboard],
  ['/app/land', 'land', Satellite],
  ['/app/crops', 'crops', Sprout],
  ['/app/yield', 'yield', BarChart3],
  ['/app/water', 'water', Droplets],
  ['/app/map', 'map', Map],
  ['/app/notes', 'notes', NotebookPen],
  ['/app/reports', 'reports', FileText],
  ['/app/settings', 'settings', Settings],
  ['/app/help', 'help', BookOpen],
]

export default function AppLayout() {
  const { user, logout } = useAuth()
  const { t, lang, setLang } = useI18n()
  const [open, setOpen] = useState(false)
  const nav = useNavigate()

  const links = (
    <nav className="space-y-1">
      {[...NAV, ...(user?.is_admin ? [['/app/feedback', 'fbInbox', Inbox]] : [])].map(([to, key, Icon]) => (
        <NavLink
          key={to}
          to={to}
          end={to === '/app'}
          onClick={() => setOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${isActive ? 'bg-forest-800 text-white' : 'text-forest-100 hover:bg-forest-800/60'}`
          }
        >
          <Icon size={18} /> {t(key)}
        </NavLink>
      ))}
    </nav>
  )

  return (
    <div className="flex min-h-full">
      {open && <div className="fixed inset-0 z-10 bg-black/40 md:hidden" onClick={() => setOpen(false)} aria-hidden="true" />}
      <aside className={`fixed inset-y-0 start-0 z-20 overflow-y-auto w-64 shrink-0 bg-forest-900 p-4 transition-transform md:static ${open ? '' : 'max-md:ltr:-translate-x-full max-md:rtl:translate-x-full'}`}>
        <div className="mb-6 flex items-center justify-between">
          <Link to="/app"><Logo tone="light" /></Link>
          <button className="text-white md:hidden" onClick={() => setOpen(false)} aria-label={t('closeMenu')}><X /></button>
        </div>
        {links}
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-gray-200 bg-white px-4 py-3">
          <button className="md:hidden" onClick={() => setOpen(true)} aria-label={t('openMenu')}><Menu /></button>
          <div className="hidden text-sm text-gray-500 sm:block">{t('coverage')} <span className="font-medium text-gray-800">{t('allRegions')}</span></div>
          <div className="flex items-center gap-3 text-sm">
            <InstallButton />
            <button className="rounded-md border border-gray-300 px-2 py-1" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')}>
              {lang === 'en' ? 'العربية' : 'English'}
            </button>
            <span className="hidden text-gray-600 sm:inline">{user?.full_name || user?.email}</span>
            <button className="flex items-center gap-1 text-gray-600 hover:text-gray-900" onClick={() => { logout(); nav('/') }}>
              <LogOut size={16} /> {t('logout')}
            </button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 md:p-6">
          <Suspense fallback={<div className="p-4 text-gray-500">{t('loading')}</div>}><Outlet /></Suspense>
        </main>
        <footer className="px-6 pb-20 text-xs text-gray-500">{t('disclaimer')}</footer>
      </div>
    </div>
  )
}
