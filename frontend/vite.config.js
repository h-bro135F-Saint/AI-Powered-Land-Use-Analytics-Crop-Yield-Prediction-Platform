import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Public address used in canonical, Open Graph, robots.txt and sitemap.xml.
// When a custom domain is added, set SITE_URL in the Vercel project env.
const SITE_URL = (process.env.SITE_URL || 'https://terrayeld-2.vercel.app').replace(/\/+$/, '')
const PUBLIC_PAGES = ['/', '/help', '/login', '/register']

function seo() {
  return {
    name: 'terrayeld-seo',
    transformIndexHtml: (html) => html.replaceAll('__SITE_URL__', SITE_URL),
    generateBundle() {
      this.emitFile({
        type: 'asset',
        fileName: 'robots.txt',
        source: `User-agent: *\nAllow: /\nDisallow: /app\nDisallow: /api\n\nSitemap: ${SITE_URL}/sitemap.xml\n`,
      })
      const urls = PUBLIC_PAGES.map((p) => `  <url><loc>${SITE_URL}${p}</loc><changefreq>${p === '/' ? 'weekly' : 'monthly'}</changefreq><priority>${p === '/' ? '1.0' : '0.5'}</priority></url>`)
      this.emitFile({
        type: 'asset',
        fileName: 'sitemap.xml',
        source: `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.join('\n')}\n</urlset>\n`,
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), seo()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000' },
  },
})
