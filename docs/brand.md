# TerraYeld brand and SEO

## Logo
A sprout rising from furrowed Saudi soil at sunrise.
- Mark source: `frontend/brand/terrayeld-mark.svg` (same drawing as `frontend/public/favicon.svg`)
- React: `frontend/src/components/Logo.jsx` (`<Logo />`, `<Logo tone="light" />` on dark, `<LogoMark />` alone)
- PNG icons in `frontend/public`: favicon-32, apple-touch-icon (180, full bleed), icon-192, icon-512, icon-maskable-512, og-image.jpg (1200x630)

## Colours
| Use | Hex |
| --- | --- |
| Forest (primary) | #14532d / #166534 / #15803d |
| Leaf | #4ade80, #bbf7d0 |
| Sun | #f5b72e |
| Soil | #a16207, furrows #e9c46a |

## Site address (SEO)
Canonical link, Open Graph URLs, `robots.txt` and `sitemap.xml` are built from `SITE_URL`
(default `https://terrayeld-2.vercel.app`). After adding a custom domain in Vercel, set
`SITE_URL=https://<domain>` in the project's Production env and redeploy.
