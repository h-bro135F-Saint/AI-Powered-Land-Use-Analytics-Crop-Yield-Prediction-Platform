import React from 'react'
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
import AppLayout from './layouts/AppLayout'
import Auth from './pages/Auth'
import Crops from './pages/Crops'
import Dashboard from './pages/Dashboard'
import FeedbackInbox from './pages/FeedbackInbox'
import FieldNotes from './pages/FieldNotes'
import Guide from './pages/Guide'
import Land from './pages/Land'
import Landing from './pages/Landing'
import MapExplorer from './pages/MapExplorer'
import Reports from './pages/Reports'
import Settings from './pages/Settings'
import Water from './pages/Water'
import Yield from './pages/Yield'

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

registerServiceWorker()

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <PwaNotices />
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
          <FeedbackButton />
        </BrowserRouter>
        {/* Vercel Web Analytics: cookieless, anonymous page views. Query
            strings are dropped before sending. */}
        <Analytics beforeSend={(e) => ({ ...e, url: e.url.split('?')[0] })} />
      </AuthProvider>
    </I18nProvider>
  </React.StrictMode>,
)
