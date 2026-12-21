import { Download, RefreshCw, Share, SquarePlus, WifiOff, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { applyUpdate, promptInstall, usePwa } from '../pwa/pwa'

// iPhone/iPad Safari has no install prompt: show the Share > Add to Home Screen steps.
function IosSteps({ onClose }) {
  const { t } = useI18n()
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="fixed inset-0 z-[1100] flex items-end justify-center bg-black/40 p-4 sm:items-center" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-labelledby="ios-install-title" className="w-full max-w-sm rounded-2xl bg-white p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-3 flex items-start justify-between gap-3">
          <h2 id="ios-install-title" className="text-base font-semibold text-gray-900">{t('iosInstallTitle')}</h2>
          <button onClick={onClose} aria-label={t('close')} className="text-gray-500"><X size={18} /></button>
        </div>
        <ol className="space-y-3 text-sm text-gray-700">
          <li className="flex items-center gap-3"><span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-forest-100 text-forest-800"><Share size={15} /></span>{t('iosStep1')}</li>
          <li className="flex items-center gap-3"><span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-forest-100 text-forest-800"><SquarePlus size={15} /></span>{t('iosStep2')}</li>
          <li className="flex items-center gap-3"><span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-forest-100 text-forest-800 text-xs font-semibold">3</span>{t('iosStep3')}</li>
        </ol>
        <p className="mt-3 text-xs text-gray-500">{t('iosSafariOnly')}</p>
      </div>
    </div>
  )
}

// "Install app" button: the browser's own install dialog where there is one
// (Android Chrome, Samsung Internet, desktop Chrome/Edge), the steps on iPhone.
// Hidden once installed or where installing isn't offered.
export function InstallButton({ className = '', label }) {
  const { t } = useI18n()
  const { installEvent, installed, isIos } = usePwa()
  const [showIos, setShowIos] = useState(false)
  if (installed || (!installEvent && !isIos)) return null
  return (
    <>
      <button
        type="button"
        onClick={() => (installEvent ? promptInstall() : setShowIos(true))}
        className={className || 'inline-flex items-center gap-1.5 rounded-md bg-forest-800 px-2.5 py-1 text-sm font-medium text-white hover:bg-forest-900'}
      >
        <Download size={15} /> {label || t('installApp')}
      </button>
      {showIos && <IosSteps onClose={() => setShowIos(false)} />}
    </>
  )
}

// Offline strip and "new version" notice, shown on every page.
export function PwaNotices() {
  const { t } = useI18n()
  const { online, updateReady } = usePwa()
  // navigator.onLine can say "online" on a weak signal that reaches nothing, so
  // also show the strip when the account could only be opened from the saved copy.
  const { offline: authOffline } = useAuth()
  return (
    <>
      {(!online || authOffline) && (
        <div role="status" className="sticky top-0 z-[1000] flex items-center justify-center gap-2 bg-amber-100 px-4 py-1.5 text-center text-xs font-medium text-amber-900 sm:text-sm">
          <WifiOff size={15} className="shrink-0" />
          <span>{t('offlineBanner')} <Link to="/app/notes" className="underline">{t('offlineNotesLink')}</Link></span>
        </div>
      )}
      {updateReady && (
        <div role="status" className="fixed inset-x-4 bottom-20 z-[1000] mx-auto flex max-w-sm items-center justify-between gap-3 rounded-xl bg-forest-900 px-4 py-3 text-sm text-white shadow-lg">
          <span>{t('updateReady')}</span>
          <button onClick={applyUpdate} className="inline-flex items-center gap-1 rounded-md bg-white px-3 py-1 font-medium text-forest-900"><RefreshCw size={14} /> {t('reload')}</button>
        </div>
      )}
    </>
  )
}
