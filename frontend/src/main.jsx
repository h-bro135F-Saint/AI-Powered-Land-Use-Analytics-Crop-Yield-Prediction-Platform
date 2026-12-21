import React, { lazy, Suspense } from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { Analytics } from '@vercel/analytics/react'
import './index.css'
import { AuthProvider, useAuth } from './hooks/useAuth'
import { I18nProvider, useI18n } from './hooks/useI18n'
import FeedbackButton from './components/FeedbackButton'
import { PwaNotices } from './components/Pwa'
import { registerServiceWorker } from './pwa/pwa'
import { Button, Notice } from './components/ui'
import Auth from './pages/Auth'
import Landing from './pages/Landing'

// The landing and sign-in pages load first; the app (maps, charts) loads on demand.
const AppLayout = lazy(() => import('./layouts/AppLayout'))
const Crops = lazy(() => import('./pages/Crops'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const FeedbackInbox = lazy(() => import('./pages/FeedbackInbox'))
const FieldNotes = lazy(() => import('./pages/FieldNotes'))
const Guide = lazy(() => import('./pages/Guide'))
const Land = lazy(() => import('./pages/Land'))
const MapExplorer = lazy(() => import('./pages/MapExplorer'))
const Reports = lazy(() => import('./pages/Reports'))
const Settings = lazy(() => import('./pages/Settings'))
const Water = lazy(() => import('./pages/Water'))
const Yield = lazy(() => import('./pages/Yield'))

function Loading() {
  const { t } = useI18n()
  return <div className="p-8 text-gray-500">{t('loading')}</div>
}

function Protected({ children }) {
  const { user, loading, failed, retry } = useAuth()
  const { t } = useI18n()
  if (loading) return <div className="p-8 text-gray-500">{t('loading')}</div>
  if (!user && failed) {
    return (
      <div className="mx-auto max-w-md space-y-3 p-8">
        <Notice kind="error">{t('networkError')}</Notice>
        <Button onClick={retry}>{t('retry')}</Button>
      </div>
    )
  }
  return user ? children : <Navigate to="/login" replace />
}

// Installable app: keeps the app on the phone so it opens offline.
registerServiceWorker()

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <PwaNotices />
          <Suspense fallback={<Loading />}>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Auth mode="login" />} />
            <Route path="/register" element={<Auth mode="register" />} />
            <Route path="/help" element={<Guide standalone />} />
            <Route path="/app" element={<Protected><AppLayout /></Protected>}>
              <Route index element={<Dashboard />} />
              <Route path="land" element={<Land />} />
              <Route path="crops" element={<Crops />} />
              <Route path="yield" element={<Yield />} />
              <Route path="water" element={<Water />} />
              <Route path="map" element={<MapExplorer />} />
              <Route path="notes" element={<FieldNotes />} />
              <Route path="reports" element={<Reports />} />
              <Route path="settings" element={<Settings />} />
              <Route path="help" element={<Guide />} />
              <Route path="feedback" element={<FeedbackInbox />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
          </Suspense>
          <FeedbackButton />
        </BrowserRouter>
        {/* Vercel Web Analytics: cookieless, anonymous page views. Query
            strings are dropped before sending. */}
        <Analytics beforeSend={(e) => ({ ...e, url: e.url.split('?')[0] })} />
      </AuthProvider>
    </I18nProvider>
  </React.StrictMode>,
)
