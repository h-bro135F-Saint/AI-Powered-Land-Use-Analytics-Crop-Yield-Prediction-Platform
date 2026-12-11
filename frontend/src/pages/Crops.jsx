import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import LocationFields from '../components/LocationFields'
import { Badge, Button, Card, Field, Input, Notice, Select, classTone, fmt } from '../components/ui'
import { useI18n } from '../hooks/useI18n'
import { api, download, errorMessage } from '../services/api'
import { QASSIM } from '../maps/BaseMap'

export const TEXTURES = [
  ['sand', 'Sand'], ['loamy_sand', 'Loamy sand'], ['sandy_loam', 'Sandy loam'], ['loam', 'Loam'], ['clay_loam', 'Clay loam'], ['clay', 'Clay'],
].map(([value, label]) => ({ value, label }))
export const IRRIGATION = [
  ['center_pivot', 'Centre pivot'], ['drip', 'Drip'], ['sprinkler', 'Sprinkler'], ['surface', 'Surface / flood'],
].map(([value, label]) => ({ value, label }))

const FACTOR_LABEL = { salinity: 'Salinity', temperature: 'Temperature', ph: 'pH', water: 'Water', texture: 'Texture' }

export default function Crops() {
  const { t } = useI18n()
  const [loc, setLoc] = useState(QASSIM)
  const [f, setF] = useState({ soil_ph: 7.8, soil_ece: 4, soil_texture: 'sandy_loam', irrigation: 'center_pivot', water_available_m3_ha: '', season_temp_c: '', nitrogen: '', phosphorus: '', potassium: '' })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const num = (v) => (v === '' ? null : Number(v))

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      const body = { latitude: loc[0], longitude: loc[1], soil_ph: num(f.soil_ph), soil_ece: num(f.soil_ece), soil_texture: f.soil_texture, irrigation: f.irrigation,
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
            <LocationFields value={loc} onChange={setLoc} height={200} />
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
          {!res && !err && <Notice>Enter your soil test values and pick the field on the map. Salinity and pH matter most.</Notice>}
          {res && (
            <>
              <Card title="Suitability by crop" subtitle={`Climate: ${res.climate_source}`} actions={
                res.analysis_id && <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `crop-recommendation-${res.analysis_id}.pdf`)}>PDF</Button>
              }>
                <div className="h-56">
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
