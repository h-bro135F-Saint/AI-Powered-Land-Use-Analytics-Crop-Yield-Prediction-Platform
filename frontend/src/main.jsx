import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import './index.css'
import { AuthProvider, useAuth } from './hooks/useAuth'
import { I18nProvider } from './hooks/useI18n'
import AppLayout from './layouts/AppLayout'
import Auth from './pages/Auth'
import Crops from './pages/Crops'
import Dashboard from './pages/Dashboard'
import Land from './pages/Land'
import Landing from './pages/Landing'
import MapExplorer from './pages/MapExplorer'
import Reports from './pages/Reports'
import Settings from './pages/Settings'
import Water from './pages/Water'
import Yield from './pages/Yield'

function Protected({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="p-8 text-gray-500">Loading…</div>
  return user ? children : <Navigate to="/login" replace />
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Auth mode="login" />} />
            <Route path="/register" element={<Auth mode="register" />} />
            <Route path="/app" element={<Protected><AppLayout /></Protected>}>
              <Route index element={<Dashboard />} />
              <Route path="land" element={<Land />} />
              <Route path="crops" element={<Crops />} />
              <Route path="yield" element={<Yield />} />
              <Route path="water" element={<Water />} />
              <Route path="map" element={<MapExplorer />} />
              <Route path="reports" element={<Reports />} />
              <Route path="settings" element={<Settings />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
  </React.StrictMode>,
)
