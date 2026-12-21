import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Writes dist/sw.js from pwa/sw-template.js with the list of built files to keep
// on the phone, so the installed app opens offline. A new build gives a new
// version string, which makes phones pick up the update.
function serviceWorker() {
  return {
    name: 'terrayeld-service-worker',
    apply: 'build',
    generateBundle(_, bundle) {
      const publicFiles = (dir, base = '') => readdirSync(dir, { withFileTypes: true }).flatMap((d) =>
        d.isDirectory() ? publicFiles(join(dir, d.name), `${base}${d.name}/`) : [`${base}${d.name}`])
      const files = [
        '/index.html',
        ...Object.keys(bundle).filter((f) => f.startsWith('assets/')).map((f) => `/${f}`),
        ...publicFiles('public').filter((f) => f !== 'sw.js').map((f) => `/${f}`),
      ]
      const version = `${new Date().toISOString().replace(/\D/g, '').slice(0, 14)}-${process.env.VERCEL_GIT_COMMIT_SHA?.slice(0, 7) || 'local'}`
      const source = readFileSync('pwa/sw-template.js', 'utf8')
        .replace("'__VERSION__'", JSON.stringify(version))
        .replace('= __PRECACHE__', `= ${JSON.stringify(files, null, 2)}`)
      this.emitFile({ type: 'asset', fileName: 'sw.js', source })
    },
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), serviceWorker()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000' },
  },
})
