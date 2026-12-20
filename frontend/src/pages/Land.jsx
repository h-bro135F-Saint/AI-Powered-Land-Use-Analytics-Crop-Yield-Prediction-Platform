import { useState } from 'react'
import { ImageOverlay, Rectangle } from 'react-leaflet'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import LocationFields from '../components/LocationFields'
import { Button, Card, Field, Input, Notice, Select, Stat, fmt } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { QASSIM } from '../maps/BaseMap'
import { api, download, errorMessage } from '../services/api'

const ZONES = { central: 'Centre', east: 'East', west: 'West', north: 'North', south: 'South' }

export const CLASS_COLOURS = { water: '#2563eb', dense_vegetation: '#15803d', sparse_vegetation: '#84cc16', built_up: '#78716c', bare: '#d9b478' }

export default function Land() {
  const { t } = useI18n()
  const today = new Date().toISOString().slice(0, 10)
  const before = new Date(Date.now() - 60 * 864e5).toISOString().slice(0, 10)
  const [loc, setLoc] = useState(QASSIM)
  const regions = useApi('/api/land/regions')
  const [region, setRegion] = useState('')
  const [focus, setFocus] = useState(null)
  const [f, setF] = useState({ start: before, end: today, max_cloud: 20 })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const list = regions.data?.regions || []
  const regionOptions = [{ value: '', label: 'Choose a region…' }, ...list.map((r) => ({ value: r.name, label: `${r.name} · ${r.name_ar} (${ZONES[r.zone] || r.zone})` }))]
  const pickRegion = (e) => {
    const name = e.target.value
    setRegion(name)
    const r = list.find((x) => x.name === name)
    if (r) {
      const p = [r.site.latitude, r.site.longitude]
      setLoc(p); setRes(null); setFocus({ center: p, zoom: 11 })
    }
  }

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      setRes((await api.post('/api/land/analyze', { latitude: loc[0], longitude: loc[1], start: f.start, end: f.end, max_cloud: Number(f.max_cloud) })).data)
    } catch (e2) { setErr(errorMessage(e2)) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('land')}</h1>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title="Location and imagery window" className="lg:col-span-3">
          <form onSubmit={run} className="space-y-4">
            <Field label="Region" hint="All 13 regions: centre, east, west, north and south. Choosing one moves the map to a farming area there; click the map to pick the exact point.">
              <Select value={region} onChange={pickRegion} options={regionOptions} />
            </Field>
            <LocationFields value={loc} onChange={setLoc} height={420} focus={focus}>
              {res && <ImageOverlay url={res.overlay.png} bounds={res.overlay.bounds} opacity={0.75} />}
              {res && <Rectangle bounds={res.overlay.bounds} pathOptions={{ color: '#fff', weight: 1, fill: false }} />}
            </LocationFields>
            <div className="grid grid-cols-3 gap-3">
              <Field label="From"><Input type="date" value={f.start} onChange={set('start')} /></Field>
              <Field label="To"><Input type="date" value={f.end} onChange={set('end')} /></Field>
              <Field label="Max cloud %"><Input type="number" min="0" max="100" value={f.max_cloud} onChange={set('max_cloud')} /></Field>
            </div>
            <Button type="submit" loading={busy}>{busy ? 'Reading Sentinel-2…' : t('run')}</Button>
          </form>
        </Card>
        <div className="space-y-4 lg:col-span-2">
          {err && <Notice kind="error">{err}</Notice>}
          {!res && !err && <Notice>Analyses a 2 km × 2 km Sentinel-2 window (10 m pixels) around the point, using the clearest scene in the date range.</Notice>}
          {res && (
            <>
              <div className="grid grid-cols-2 gap-4">
                <Stat label="Mean NDVI" value={res.ndvi.mean} hint={`90th percentile ${res.ndvi.p90}`} />
                <Stat label="Vegetation cover" value={`${fmt(res.vegetation_cover * 100, 1)}%`} hint={`${fmt(res.valid_pixel_share * 100)}% clear pixels`} />
              </div>
              <Card title={res.region ? `Land cover · ${res.region.name} (${res.region.name_ar})` : 'Land cover in the window'} subtitle={`${res.scene.id} · ${res.scene.datetime.slice(0, 10)} · ${fmt(res.scene.cloud_cover, 1)}% cloud`} actions={
                res.analysis_id && <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `land-${res.analysis_id}.pdf`)}>PDF</Button>
              }>
                <div className="h-48">
                  <ResponsiveContainer>
                    <PieChart>
                      <Pie data={res.classes.filter((c) => c.share > 0)} dataKey="share" nameKey="label" innerRadius={45} outerRadius={75}>
                        {res.classes.filter((c) => c.share > 0).map((c) => <Cell key={c.class} fill={CLASS_COLOURS[c.class]} />)}
                      </Pie>
                      <Tooltip formatter={(v) => `${(v * 100).toFixed(1)}%`} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <ul className="mt-2 space-y-1 text-sm">
                  {res.classes.map((c) => (
                    <li key={c.class} className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm" style={{ background: CLASS_COLOURS[c.class] }} />{c.label}</span>
                      <span className="tabular-nums text-gray-600">{(c.share * 100).toFixed(1)}%</span>
                    </li>
                  ))}
                </ul>
              </Card>
              <Notice kind="warn">{res.method} NDVI shows vegetation presence, not yield.</Notice>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
