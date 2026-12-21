// Installable-app support: service worker registration, the browser's install
// prompt, update notice and online/offline state, shared through one small store.
import { useSyncExternalStore } from 'react'

const ua = typeof navigator !== 'undefined' ? navigator.userAgent : ''
const isIos = /iphone|ipad|ipod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
const standalone = () =>
  window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone === true

let state = {
  installEvent: null, // Android/desktop Chrome & Edge: the deferred beforeinstallprompt
  installed: standalone(),
  isIos,
  online: navigator.onLine,
  updateReady: false,
}
let waitingWorker = null
const listeners = new Set()
const set = (patch) => {
  state = { ...state, ...patch }
  listeners.forEach((l) => l())
}

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault() // show our own button instead of the mini-infobar
  set({ installEvent: e })
})
window.addEventListener('appinstalled', () => set({ installEvent: null, installed: true }))
window.addEventListener('online', () => set({ online: true }))
window.addEventListener('offline', () => set({ online: false }))
window.matchMedia?.('(display-mode: standalone)').addEventListener?.('change', () => set({ installed: standalone() }))

export function registerServiceWorker() {
  if (!import.meta.env.PROD || !('serviceWorker' in navigator)) return
  window.addEventListener('load', async () => {
    try {
      const reg = await navigator.serviceWorker.register('/sw.js')
      const watch = (worker) => {
        if (!worker) return
        worker.addEventListener('statechange', () => {
          // "installed" while another worker controls the page = a new version is waiting.
          if (worker.state === 'installed' && navigator.serviceWorker.controller) {
            waitingWorker = worker
            set({ updateReady: true })
          }
        })
      }
      if (reg.waiting && navigator.serviceWorker.controller) {
        waitingWorker = reg.waiting
        set({ updateReady: true })
      }
      reg.addEventListener('updatefound', () => watch(reg.installing))
      // Look for a new version when the app comes back to the foreground.
      document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && reg.update().catch(() => {}))
      // Ask the browser not to clear saved field notes when space runs low.
      navigator.storage?.persist?.().catch(() => {})
    } catch {
      /* no offline support; the site still works online */
    }
  })
  let reloading = false
  // Reload only when the user tapped "Reload" for a new version; the first
  // install also changes the controller and must not reload the page.
  navigator.serviceWorker.addEventListener('controllerchange', () => {
    if (reloading || !updateRequested) return
    reloading = true
    window.location.reload()
  })
}

export async function promptInstall() {
  const e = state.installEvent
  if (!e) return null
  e.prompt()
  const { outcome } = await e.userChoice
  set({ installEvent: null, installed: outcome === 'accepted' || state.installed })
  return outcome
}

let updateRequested = false
export function applyUpdate() {
  updateRequested = true
  if (waitingWorker) waitingWorker.postMessage('SKIP_WAITING')
  else window.location.reload()
}

const subscribe = (l) => { listeners.add(l); return () => listeners.delete(l) }
export const usePwa = () => useSyncExternalStore(subscribe, () => state)
