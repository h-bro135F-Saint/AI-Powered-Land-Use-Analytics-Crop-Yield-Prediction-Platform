import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import LocationFields from '../components/LocationFields'
import { Badge, Button, Card, Field, Input, Notice, Select, classTone, fmt } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { api, download, errorMessage } from '../services/api'
import { QASSIM } from '../maps/BaseMap'

export const TEXTURES = [
  ['sand', 'Sand'], ['loamy_sand', 'Loamy sand'], ['sandy_loam', 'Sandy loam'], ['loam', 'Loam'], ['clay_loam', 'Clay loam'], ['clay', 'Clay'],
].map(([value, label]) => ({ value, label }))
export const IRRIGATION = [
  ['center_pivot', 'Centre pivot'], ['drip', 'Drip'], ['sprinkler', 'Sprinkler'], ['surface', 'Surface / flood'],
].map(([value, label]) => ({ value, label }))

const ZONES = { central: 'Centre', east: 'East', west: 'West', north: 'North', south: 'South' }
const TEXTURE_LABEL = Object.fromEntries(TEXTURES.map((x) => [x.value, x.label.toLowerCase()]))

const FACTOR_LABEL = { salinity: 'Salinity', temperature: 'Temperature', ph: 'pH', water: 'Water', texture: 'Texture' }

export default function Crops() {
  const { t } = useI18n()
  const [loc, setLoc] = useState(QASSIM)
  const regions = useApi('/api/crops/regions')
  const [region, setRegion] = useState('')
  const [focus, setFocus] = useState(null)
  const [f, setF] = useState({ soil_ph: 7.8, soil_ece: 4, soil_texture: 'sandy_loam', irrigation: 'center_pivot', water_available_m3_ha: '', season_temp_c: '', nitrogen: '', phosphorus: '', potassium: '' })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const num = (v) => (v === '' ? null : Number(v))

  const list = regions.data?.regions || []
  const regionOptions = [{ value: '', label: 'Nearest to the map point' }, ...list.map((r) => ({ value: r.name, label: `${r.name} · ${r.name_ar} (${ZONES[r.zone] || r.zone})` }))]
  const picked = list.find((x) => x.name === region)
  const pickRegion = (e) => {
    const name = e.target.value
    setRegion(name)
    const r = list.find((x) => x.name === name)
    if (r) {
      const p = [r.site.latitude, r.site.longitude]
      setLoc(p); setRes(null); setFocus({ center: p, zoom: 10 })
      setF({ ...f, soil_ph: r.defaults.soil_ph, soil_ece: r.defaults.soil_ece, soil_texture: r.defaults.soil_texture })
    }
  }

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      const body = { latitude: loc[0], longitude: loc[1], region: region || null, soil_ph: num(f.soil_ph), soil_ece: num(f.soil_ece), soil_texture: f.soil_texture, irrigation: f.irrigation,
        water_available_m3_ha: num(f.water_available_m3_ha), season_temp_c: num(f.season_temp_c), nitrogen: num(f.nitrogen), phosphorus: num(f.phosphorus), potassium: num(f.potassium) }
      setRes((await api.post('/api/crops/recommend', body)).data)
    } catch (e2) { setErr(errorMessage(e2)) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('crops')}</h1>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title="Site and soil" className="lg:col-span-2">
          <form onSubmit={run} className="space-y-4">
            <Field label="Region" hint="All 13 regions. Choosing one moves the map to a farming area there and fills in its typical topsoil; replace them with your lab results.">
              <Select value={region} onChange={pickRegion} options={regionOptions} />
            </Field>
            {picked && (
              <p className="text-xs text-gray-500">
                {picked.site.label}: {fmt(picked.elevation_m)} m elevation
                {picked.soil ? ` · topsoil pH ${picked.soil.ph}, sand ${picked.soil.sand}% / silt ${picked.soil.silt}% / clay ${picked.soil.clay}% (SoilGrids)` : ' · no regional soil data, generic defaults'}. Salinity has no regional map: use your lab ECe.
              </p>
            )}
            <LocationFields value={loc} onChange={setLoc} height={200} focus={focus} />
            <div className="grid grid-cols-2 gap-3">
              <Field label="Soil pH"><Input type="number" step="0.1" required value={f.soil_ph} onChange={set('soil_ph')} /></Field>
              <Field label="Soil salinity ECe (dS/m)"><Input type="number" step="0.1" required value={f.soil_ece} onChange={set('soil_ece')} /></Field>
              <Field label="Soil texture"><Select value={f.soil_texture} onChange={set('soil_texture')} options={TEXTURES} /></Field>
              <Field label="Irrigation"><Select value={f.irrigation} onChange={set('irrigation')} options={IRRIGATION} /></Field>
              <Field label="Water available (m³/ha/season)" hint="Optional"><Input type="number" value={f.water_available_m3_ha} onChange={set('water_available_m3_ha')} /></Field>
              <Field label="Season mean temp. (°C)" hint="Optional: default uses NASA POWER"><Input type="number" step="0.1" value={f.season_temp_c} onChange={set('season_temp_c')} /></Field>
              <Field label="N (mg/kg)" hint="Optional"><Input type="number" value={f.nitrogen} onChange={set('nitrogen')} /></Field>
              <Field label="P (mg/kg)" hint="Optional"><Input type="number" value={f.phosphorus} onChange={set('phosphorus')} /></Field>
              <Field label="K (mg/kg)" hint="Optional"><Input type="number" value={f.potassium} onChange={set('potassium')} /></Field>
            </div>
            <Button type="submit" loading={busy} className="w-full">{busy ? t('running') : t('run')}</Button>
          </form>
        </Card>
        <div className="space-y-4 lg:col-span-3">
          {err && <Notice kind="error">{err}</Notice>}
          {!res && !err && <Notice>Pick a region or click your field on the map, then enter your soil test values. Salinity and pH matter most. Each crop is scored at every month it can be planted, and the best month is shown.</Notice>}
          {res && (
            <>
              <Card title={`Suitability by crop${res.region ? ` · ${res.region.name}` : ''}`} subtitle={`Climate: ${res.climate_source}${res.site_used ? ` · soil pH ${res.site_used.soil_ph}, ECe ${res.site_used.soil_ece} dS/m, ${TEXTURE_LABEL[res.site_used.soil_texture] || res.site_used.soil_texture} · ${fmt(res.site_used.elevation_m)} m` : ''}`} actions={
                res.analysis_id && <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `crop-recommendation-${res.analysis_id}.pdf`)}>PDF</Button>
              }>
                <div className="h-80">
                  <ResponsiveContainer>
                    <BarChart data={res.results} layout="vertical" margin={{ left: 40 }}>
                      <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                      <XAxis type="number" domain={[0, 100]} />
                      <YAxis type="category" dataKey="name_en" width={150} tick={{ fontSize: 12 }} />
                      <Tooltip formatter={(v) => [`${v} / 100`, 'Score']} />
                      <Bar dataKey="score" fill="#15803d" radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>
              {res.results.map((r) => (
                <Card key={r.crop}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="font-semibold">{r.name_en} <span className="font-normal text-gray-500">· {r.name_ar}</span></h3>
                      <p className="text-xs text-gray-500">Planting {r.planting_date} · season mean {r.season_temp_c} °C · water need {fmt(r.water_need_m3_ha)} m³/ha</p>
                    </div>
                    <div className="flex items-center gap-2"><span className="text-xl font-semibold tabular-nums">{r.score}</span><Badge tone={classTone(r.class)}>{r.class}</Badge></div>
                  </div>
                  <div className="mt-3 grid grid-cols-5 gap-2">
                    {Object.entries(r.factors).map(([k, v]) => (
                      <div key={k}>
                        <div className="text-xs text-gray-500">{FACTOR_LABEL[k]}</div>
                        <div className="mt-1 h-1.5 rounded bg-gray-100"><div className="h-1.5 rounded bg-forest-600" style={{ width: `${v * 100}%` }} /></div>
                      </div>
                    ))}
                  </div>
                  {[...r.limitations, ...r.notes].length > 0 && (
                    <ul className="mt-3 list-disc space-y-1 ps-5 text-sm text-gray-700">{[...r.limitations, ...r.notes].map((l) => <li key={l}>{l}</li>)}</ul>
                  )}
                </Card>
              ))}
              <Notice>{res.method} {res.advice.join(' ')}</Notice>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
