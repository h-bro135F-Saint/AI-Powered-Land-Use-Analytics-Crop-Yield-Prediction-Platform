import { useState } from 'react'
import { ImageOverlay, Rectangle } from 'react-leaflet'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import LocationFields from '../components/LocationFields'
import { ApiText, Button, Card, Field, Input, Notice, Select, Stat, fmt } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { QASSIM } from '../maps/BaseMap'
import { api, download, errorMessage } from '../services/api'

export const CLASS_COLOURS = { water: '#2563eb', dense_vegetation: '#15803d', sparse_vegetation: '#84cc16', built_up: '#78716c', bare: '#d9b478' }

export default function Land() {
  const { t, regionLabel, regionName } = useI18n()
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
  const regionOptions = [{ value: '', label: t('chooseRegion') }, ...list.map((r) => ({ value: r.name, label: regionLabel(r) }))]
  const pickRegion = (e) => {
    const name = e.target.value
    setRegion(name)
    const r = list.find((x) => x.name === name)
    if (r) {
      const s = r.land_site || r.site
      const p = [s.latitude, s.longitude]
      setLoc(p); setRes(null); setFocus({ center: p, zoom: 11 })
    }
  }
  const classLabel = (c) => t(`cls_${c.class}`) === `cls_${c.class}` ? c.label : t(`cls_${c.class}`)

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      setRes((await api.post('/api/land/analyze', { latitude: loc[0], longitude: loc[1], start: f.start, end: f.end, max_cloud: Number(f.max_cloud) })).data)
    } catch (e2) { setErr(errorMessage(e2, t)) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('land')}</h1>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title={t('locWindow')} className="lg:col-span-3">
          <form onSubmit={run} className="space-y-4">
            <Field label={t('region')} hint={t('landRegionHint')}>
              <Select value={region} onChange={pickRegion} options={regionOptions} />
            </Field>
            <LocationFields value={loc} onChange={setLoc} height={420} focus={focus}>
              {res && <ImageOverlay url={res.overlay.png} bounds={res.overlay.bounds} opacity={0.75} />}
              {res && <Rectangle bounds={res.overlay.bounds} pathOptions={{ color: '#fff', weight: 1, fill: false }} />}
            </LocationFields>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <Field label={t('from')}><Input type="date" required value={f.start} max={f.end} onChange={set('start')} /></Field>
              <Field label={t('to')}><Input type="date" required value={f.end} min={f.start} max={today} onChange={set('end')} /></Field>
              <Field label={t('maxCloud')}><Input type="number" min="0" max="100" required value={f.max_cloud} onChange={set('max_cloud')} /></Field>
            </div>
            <Button type="submit" loading={busy}>{busy ? t('readingS2') : t('run')}</Button>
          </form>
        </Card>
        <div className="space-y-4 lg:col-span-2">
          {err && <Notice kind="error">{err}</Notice>}
          {!res && !err && <Notice>{t('landIntro')}</Notice>}
          {res && (
            <>
              <div className="grid grid-cols-2 gap-4">
                <Stat label={t('meanNdvi')} value={res.ndvi.mean} hint={t('p90', { v: res.ndvi.p90 })} />
                <Stat label={t('vegCover')} value={`${fmt(res.vegetation_cover * 100, 1)}%`} hint={t('clearPixels', { v: fmt(res.valid_pixel_share * 100) })} />
              </div>
              <Card title={res.region ? t('landCoverIn', { r: regionName(res.region) }) : t('landCoverWindow')} subtitle={<span dir="ltr">{res.scene.id} · {res.scene.datetime.slice(0, 10)} · {t('cloudPct', { v: fmt(res.scene.cloud_cover, 1) })}</span>} actions={
                res.analysis_id && <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `land-${res.analysis_id}.pdf`).catch((e2) => setErr(errorMessage(e2, t)))}>PDF</Button>
              }>
                <div className="h-48" dir="ltr">
                  <ResponsiveContainer>
                    <PieChart>
                      <Pie data={res.classes.filter((c) => c.share > 0).map((c) => ({ ...c, label: classLabel(c) }))} dataKey="share" nameKey="label" innerRadius={45} outerRadius={75}>
                        {res.classes.filter((c) => c.share > 0).map((c) => <Cell key={c.class} fill={CLASS_COLOURS[c.class]} />)}
                      </Pie>
                      <Tooltip formatter={(v) => `${(v * 100).toFixed(1)}%`} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <ul className="mt-2 space-y-1 text-sm">
                  {res.classes.map((c) => (
                    <li key={c.class} className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm" style={{ background: CLASS_COLOURS[c.class] }} />{classLabel(c)}</span>
                      <span className="tabular-nums text-gray-600">{(c.share * 100).toFixed(1)}%</span>
                    </li>
                  ))}
                </ul>
              </Card>
              <Notice kind="warn"><ApiText as="p">{res.method}</ApiText><p className="mt-1">{t('ndviNote')}</p></Notice>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
