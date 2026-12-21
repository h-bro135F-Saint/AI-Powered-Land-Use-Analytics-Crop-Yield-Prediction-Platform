import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import LocationFields from '../components/LocationFields'
import { ApiText, Badge, Button, Card, Field, Input, Notice, Select, classTone, fmt } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { api, download, errorMessage } from '../services/api'
import { QASSIM } from '../maps/BaseMap'

export const TEXTURE_KEYS = ['sand', 'loamy_sand', 'sandy_loam', 'loam', 'clay_loam', 'clay']
export const IRRIGATION_KEYS = ['center_pivot', 'drip', 'sprinkler', 'surface']
export const textureOptions = (t) => TEXTURE_KEYS.map((value) => ({ value, label: t(`tex_${value}`) }))
export const irrigationOptions = (t) => IRRIGATION_KEYS.map((value) => ({ value, label: t(`irr_${value}`) }))

export default function Crops() {
  const { t, lang, regionLabel, regionName } = useI18n()
  const [loc, setLoc] = useState(QASSIM)
  const regions = useApi('/api/crops/regions')
  const [region, setRegion] = useState('')
  const [focus, setFocus] = useState(null)
  const [f, setF] = useState({ soil_ph: 7.8, soil_ece: '', soil_texture: 'sandy_loam', irrigation: 'center_pivot', water_available_m3_ha: '', season_temp_c: '', nitrogen: '', phosphorus: '', potassium: '' })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const [pointSal, setPointSal] = useState(null)
  const [eceTyped, setEceTyped] = useState(false)
  const set = (k) => (e) => { if (k === 'soil_ece') setEceTyped(true); setF({ ...f, [k]: e.target.value }) }

  // Salinity follows the map point (ISRIC salinity map) until the user types a lab value.
  useEffect(() => {
    let live = true
    api.get('/api/crops/site', { params: { latitude: loc[0], longitude: loc[1] } })
      .then(({ data }) => {
        if (!live) return
        setPointSal(data.salinity)
        if (!eceTyped && data.salinity?.ece != null) setF((prev) => ({ ...prev, soil_ece: data.salinity.ece }))
      })
      .catch(() => { if (live) setPointSal(null) })
    return () => { live = false }
  }, [loc[0], loc[1]])
  const num = (v) => (v === '' ? null : Number(v))

  const list = regions.data?.regions || []
  const regionOptions = [{ value: '', label: t('nearestRegion') }, ...list.map((r) => ({ value: r.name, label: regionLabel(r) }))]
  const cropName = (r) => (lang === 'ar' ? r.name_ar : r.name_en)
  const picked = list.find((x) => x.name === region)
  const pickRegion = (e) => {
    const name = e.target.value
    setRegion(name)
    const r = list.find((x) => x.name === name)
    if (r) {
      const p = [r.site.latitude, r.site.longitude]
      setLoc(p); setRes(null); setFocus({ center: p, zoom: 10 })
      setF({ ...f, soil_ph: r.defaults.soil_ph, soil_ece: eceTyped ? f.soil_ece : r.defaults.soil_ece, soil_texture: r.defaults.soil_texture })
    }
  }

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      const body = { latitude: loc[0], longitude: loc[1], region: region || null, soil_ph: num(f.soil_ph), soil_ece: num(f.soil_ece), soil_texture: f.soil_texture, irrigation: f.irrigation,
        water_available_m3_ha: num(f.water_available_m3_ha), season_temp_c: num(f.season_temp_c), nitrogen: num(f.nitrogen), phosphorus: num(f.phosphorus), potassium: num(f.potassium) }
      setRes((await api.post('/api/crops/recommend', body)).data)
    } catch (e2) { setErr(errorMessage(e2, t)) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('crops')}</h1>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title={t('siteSoil')} className="lg:col-span-2">
          <form onSubmit={run} className="space-y-4">
            <Field label={t('region')} hint={t('cropsRegionHint')}>
              <Select value={region} onChange={pickRegion} options={regionOptions} />
            </Field>
            {picked && (
              <p className="text-xs text-gray-500">
                {lang === 'ar' ? regionName(picked) : picked.site.label}: {t('elevationM', { v: fmt(picked.elevation_m) })}
                {' · '}{picked.soil ? t('topsoil', picked.soil) : t('noSoil')}. {picked.salinity ? t('salinityMap', { v: picked.salinity.ece }) : t('salinityNoMap')}
              </p>
            )}
            <LocationFields value={loc} onChange={setLoc} height={200} focus={focus} />
            <div className="grid grid-cols-2 gap-3">
              <Field label={t('soilPh')}><Input type="number" step="0.1" required value={f.soil_ph} onChange={set('soil_ph')} /></Field>
              <Field label={t('soilEce')} hint={pointSal && !eceTyped ? t('salinityPoint', { v: pointSal.ece }) : null}><Input type="number" step="0.1" min="0" max="60" value={f.soil_ece} onChange={set('soil_ece')} /></Field>
              <Field label={t('soilTexture')}><Select value={f.soil_texture} onChange={set('soil_texture')} options={textureOptions(t)} /></Field>
              <Field label={t('irrigation')}><Select value={f.irrigation} onChange={set('irrigation')} options={irrigationOptions(t)} /></Field>
              <Field label={t('waterAvail')} hint={t('optional')}><Input type="number" value={f.water_available_m3_ha} onChange={set('water_available_m3_ha')} /></Field>
              <Field label={t('seasonTemp')} hint={t('seasonTempHint')}><Input type="number" step="0.1" value={f.season_temp_c} onChange={set('season_temp_c')} /></Field>
              <Field label="N (mg/kg)" hint={t('optional')}><Input type="number" value={f.nitrogen} onChange={set('nitrogen')} /></Field>
              <Field label="P (mg/kg)" hint={t('optional')}><Input type="number" value={f.phosphorus} onChange={set('phosphorus')} /></Field>
              <Field label="K (mg/kg)" hint={t('optional')}><Input type="number" value={f.potassium} onChange={set('potassium')} /></Field>
            </div>
            <Button type="submit" loading={busy} className="w-full">{busy ? t('running') : t('run')}</Button>
          </form>
        </Card>
        <div className="space-y-4 lg:col-span-3">
          {err && <Notice kind="error">{err}</Notice>}
          {!res && !err && <Notice>{t('cropsIntro')}</Notice>}
          {res && (
            <>
              <Card title={`${t('suitByCrop')}${res.region ? ` · ${regionName(res.region)}` : ''}`} subtitle={<>{t('climate', { v: '' })}<ApiText>{res.climate_source}</ApiText>{res.site_used ? <> · <bdi dir="ltr">pH {res.site_used.soil_ph}, ECe {res.site_used.soil_ece} dS/m</bdi>, {t(`tex_${res.site_used.soil_texture}`)} · {t('elevationM', { v: fmt(res.site_used.elevation_m) })}</> : null}</>} actions={
                res.analysis_id && <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `crop-recommendation-${res.analysis_id}.pdf`).catch((e2) => setErr(errorMessage(e2, t)))}>PDF</Button>
              }>
                <div className="h-80" dir="ltr">
                  <ResponsiveContainer>
                    <BarChart data={res.results.map((r) => ({ ...r, label: cropName(r) }))} layout="vertical" margin={{ left: 8, right: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                      <XAxis type="number" domain={[0, 100]} />
                      <YAxis type="category" dataKey="label" width={lang === 'ar' ? 110 : 170} tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(v) => [`${v} / 100`, t('score')]} />
                      <Bar dataKey="score" fill="#15803d" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
              {res.results.map((r) => (
                <Card key={r.crop}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="font-semibold">{cropName(r)} <span className="font-normal text-gray-500">· {lang === 'ar' ? <bdi>{r.name_en}</bdi> : r.name_ar}</span></h3>
                      <p className="text-xs text-gray-500">{t('plantingLine', { date: r.planting_date, temp: r.season_temp_c, water: fmt(r.water_need_m3_ha) })}</p>
                    </div>
                    <div className="flex items-center gap-2"><span className="text-xl font-semibold tabular-nums">{r.score}</span><Badge tone={classTone(r.class)}>{t(`class_${r.class}`)}</Badge></div>
                  </div>
                  <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-5">
                    {Object.entries(r.factors).map(([k, v]) => (
                      <div key={k}>
                        <div className="text-xs text-gray-500">{t(`fac_${k}`)}</div>
                        <div className="mt-1 h-1.5 rounded bg-gray-100"><div className="h-1.5 rounded bg-forest-600" style={{ width: `${v * 100}%` }} /></div>
                      </div>
                    ))}
                  </div>
                  {[...r.limitations, ...r.notes].length > 0 && (
                    <ul lang="en" dir="ltr" className="mt-3 list-disc space-y-1 ps-5 text-start text-sm text-gray-700">{[...r.limitations, ...r.notes].map((l) => <li key={l}>{l}</li>)}</ul>
                  )}
                </Card>
              ))}
              <Notice><ApiText as="p">{res.method} {res.advice.join(' ')}</ApiText></Notice>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
