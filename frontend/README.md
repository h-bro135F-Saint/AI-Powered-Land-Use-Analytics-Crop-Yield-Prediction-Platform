# TerraYeld 2 frontend

React 19 + Vite + Tailwind CSS 4 + React Leaflet + Recharts.

```bash
npm install
npm run dev        # http://localhost:5173, proxies /api to http://localhost:8000
npm run build      # production bundle in dist/
```

Set `VITE_API_URL` when the API is served from another origin.

Pages: landing, login/register, dashboard, land analysis (Sentinel-2 overlay),
crop recommendation, yield prediction, water analytics, map explorer (farms and
saved analyses), reports (PDF / Excel), settings. English and Arabic (RTL)
switch from the header; Arabic currently covers navigation and main labels.
