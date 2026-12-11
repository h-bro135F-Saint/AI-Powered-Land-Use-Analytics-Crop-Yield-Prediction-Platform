import { useEffect, useState } from 'react'
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import LocationFields from '../components/LocationFields'
import { Button, Card, Field, Input, Notice, Select, Stat, fmt } from '../components/ui'
import { useI18n } from '../hooks/useI18n'
import { QASSIM } from '../maps/BaseMap'
import { api, download, errorMessage } from '../services/api'
import { IRRIGATION } from './Crops'

export default function Water() {
  const { t } = useI18n()
  const [crops, setCrops] = useState([])
  const [loc, setLoc] = useState(QASSIM)
  const [f, setF] = useState({ crop: 'wheat', planting_date: `${new Date().getFullYear()}-11-15`, irrigation: 'center_pivot', area_ha: 10 })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  useEffect(() => { api.get('/api/crops').then((r) => setCrops(r.data)) }, [])

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      setRes((await api.post('/api/water/estimate', { ...f, area_ha: f.area_ha ? Number(f.area_ha) : null, latitude: loc[0], longitude: loc[1] })).data)
    } catch (e2) { setErr(errorMessage(e2)) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('water')}</h1>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title="Crop and season" className="lg:col-span-2">
          <form onSubmit={run} className="space-y-4">
            <LocationFields value={loc} onChange={setLoc} height={200} />
            <div className="grid grid-cols-2 gap-3">
              <Field label="Crop"><Select value={f.crop} onChange={set('crop')} options={crops.map((c) => ({ value: c.key, label: c.name_en }))} /></Field>
              <Field label="Planting date"><Input type="date" required value={f.planting_date} onChange={set('planting_date')} /></Field>
              <Field label="Irrigation"><Select value={f.irrigation} onChange={set('irrigation')} options={IRRIGATION} /></Field>
              <Field label="Area (ha)"><Input type="number" step="0.1" value={f.area_ha} onChange={set('area_ha')} /></Field>
            </div>
            <Button type="submit" loading={busy} className="w-full">{busy ? t('running') : t('run')}</Button>
          </form>
        </Card>
        <div className="space-y-4 lg:col-span-3">
          {err && <Notice kind="error">{err}</Notice>}
          {!res && !err && <Notice>Future seasons use a typical year built from the last 10 years of NASA POWER weather. Past seasons use the observed weather.</Notice>}
          {res && (
            <>
              <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
                <Stat label="Seasonal crop ET" value={`${fmt(res.seasonal_etc_mm)} mm`} hint={`ET0 ${fmt(res.seasonal_et0_mm)} mm`} />
                <Stat label="Net irrigation" value={`${fmt(res.net_irrigation_mm)} mm`} hint={`after ${fmt(res.seasonal_eff_rain_mm)} mm effective rain`} />
                <Stat label="Gross irrigation" value={`${fmt(res.gross_irrigation_m3_per_ha)} m³/ha`} hint={`efficiency ${res.irrigation_efficiency * 100}%`} />
                <Stat label="Whole field" value={res.gross_irrigation_m3_total ? `${fmt(res.gross_irrigation_m3_total)} m³` : '—'} hint={`peak ${res.peak_daily_etc_mm} mm/day`} />
              </div>
              <Card title={`Daily water use · ${res.crop_name}`} subtitle={res.weather_source} actions={
                <div className="flex gap-2">
                  <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `water-${res.analysis_id}.pdf`)}>PDF</Button>
                  <Button variant="secondary" onClick={() => download('/api/reports/excel', `water-${res.analysis_id}.xlsx`, { method: 'post', data: { analysis_ids: [res.analysis_id] } })}>Excel</Button>
                </div>
              }>
                <div className="h-72">
                  <ResponsiveContainer>
                    <ComposedChart data={res.daily}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={40} />
                      <YAxis yAxisId="mm" label={{ value: 'mm/day', angle: -90, position: 'insideLeft', fontSize: 12 }} />
                      <YAxis yAxisId="kc" orientation="right" domain={[0, 1.4]} label={{ value: 'Kc', angle: 90, position: 'insideRight', fontSize: 12 }} />
                      <Tooltip />
                      <Legend />
                      <Area yAxisId="mm" type="monotone" dataKey="etc_mm" name="Crop ET (ETc)" stroke="#15803d" fill="#bbf7d0" />
                      <Line yAxisId="mm" type="monotone" dataKey="et0_mm" name="Reference ET0" stroke="#a16207" dot={false} strokeWidth={1.5} />
                      <Line yAxisId="kc" type="stepAfter" dataKey="kc" name="Kc" stroke="#6b7280" dot={false} strokeDasharray="4 3" />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </Card>
              <Notice kind="warn">{res.caveats.join(' ')}</Notice>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
