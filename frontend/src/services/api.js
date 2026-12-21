import axios from 'axios'

export const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || '' })

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('ty_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401 && localStorage.getItem('ty_token')) {
      localStorage.removeItem('ty_token')
      localStorage.removeItem('ty_user')
      window.location.assign('/login')
    }
    return Promise.reject(err)
  },
)

// Turns an API error into one readable sentence. Pass the i18n `t` to get the
// messages the UI knows in the current language.
export function errorMessage(err, t) {
  const tr = (k, fallback) => (t ? t(k) : fallback)
  if (err?.response?.status === 429) return tr('tooMany', 'Too many requests, slow down.')
  if (err && !err.response && err.request) return tr('networkError', 'Cannot reach the server. Check your connection and try again.')
  let d = err?.response?.data?.detail
  if (Array.isArray(d)) {
    d = d.map((x) => {
      const field = x.loc?.filter((p) => p !== 'body').slice(-1)[0]
      const msg = String(x.msg || '').replace(/^Value error, /, '')
      return field != null ? `${field}: ${msg}` : msg
    }).join('; ')
  }
  if (typeof d === 'string') {
    if (d.includes('outside Saudi Arabia')) return tr('outsideSaudi', d)
    if (d.includes('NASA POWER weather service')) return tr('weatherDown', d)
    if (d.includes('satellite catalogue could not be reached')) return tr('satelliteDown', d)
    if (d.includes('imagery could not be read')) return tr('imageryDown', d)
    if (d.startsWith('No Sentinel-2 scene')) return tr('noScene', d)
  }
  if (!d && err?.response?.status >= 500) return tr('serverError', 'The server had a problem. Please try again in a minute.')
  if (d && typeof d !== 'string') d = JSON.stringify(d)
  return d || err?.message || tr('genericError', 'Something went wrong')
}

export async function download(url, filename, { method = 'get', data } = {}) {
  const r = await api.request({ url, method, data, responseType: 'blob' })
  const href = URL.createObjectURL(r.data)
  const a = document.createElement('a')
  a.href = href
  a.download = filename
  a.click()
  URL.revokeObjectURL(href)
}
