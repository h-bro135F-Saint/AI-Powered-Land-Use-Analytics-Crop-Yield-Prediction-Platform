import { useEffect, useState } from 'react'
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import LocationFields from '../components/LocationFields'
import { ApiText, Button, Card, Field, Input, Notice, Select, Stat, fmt } from '../components/ui'
import { useI18n } from '../hooks/useI18n'
import { QASSIM } from '../maps/BaseMap'
import { api, download, errorMessage } from '../services/api'
import { irrigationOptions } from './Crops'

export default function Water() {
  const { t, lang } = useI18n()
  const [crops, setCrops] = useState([])
  const [loc, setLoc] = useState(QASSIM)
  const [f, setF] = useState({ crop: 'wheat', planting_date: `${new Date().getFullYear()}-11-15`, irrigation: 'center_pivot', area_ha: 10 })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  useEffect(() => { api.get('/api/crops').then((r) => setCrops(r.data)).catch(() => setErr(t('cropsLoadError'))) }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      setRes((await api.post('/api/water/estimate', { ...f, area_ha: f.area_ha ? Number(f.area_ha) : null, latitude: loc[0], longitude: loc[1] })).data)
    } catch (e2) { setErr(errorMessage(e2, t)) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('water')}</h1>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title={t('cropSeason')} className="lg:col-span-2">
          <form onSubmit={run} className="space-y-4">
            <LocationFields value={loc} onChange={setLoc} height={200} />
            <div className="grid grid-cols-2 gap-3">
              <Field label={t('crop')}><Select value={f.crop} onChange={set('crop')} options={crops.map((c) => ({ value: c.key, label: lang === 'ar' ? c.name_ar : c.name_en }))} /></Field>
              <Field label={t('plantingDate')}><Input type="date" required value={f.planting_date} onChange={set('planting_date')} /></Field>
              <Field label={t('irrigation')}><Select value={f.irrigation} onChange={set('irrigation')} options={irrigationOptions(t)} /></Field>
              <Field label={t('areaHa')}><Input type="number" step="0.1" min="0.1" value={f.area_ha} onChange={set('area_ha')} /></Field>
            </div>
            <Button type="submit" loading={busy} className="w-full">{busy ? t('running') : t('run')}</Button>
          </form>
        </Card>
        <div className="space-y-4 lg:col-span-3">
          {err && <Notice kind="error">{err}</Notice>}
          {!res && !err && <Notice>{t('waterIntro')}</Notice>}
          {res && (
            <>
              <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
                <Stat label={t('seasonalEtc')} value={`${fmt(res.seasonal_etc_mm)} mm`} hint={t('et0', { v: fmt(res.seasonal_et0_mm) })} />
                <Stat label={t('netIrr')} value={`${fmt(res.net_irrigation_mm)} mm`} hint={t('afterRain', { v: fmt(res.seasonal_eff_rain_mm) })} />
                <Stat label={t('grossIrr')} value={`${fmt(res.gross_irrigation_m3_per_ha)} m³/ha`} hint={t('efficiency', { v: Math.round(res.irrigation_efficiency * 100) })} />
                <Stat label={t('wholeField')} value={res.gross_irrigation_m3_total ? `${fmt(res.gross_irrigation_m3_total)} m³` : '—'} hint={t('peak', { v: res.peak_daily_etc_mm })} />
              </div>
              <Card title={t('dailyUse', { c: (lang === 'ar' && crops.find((c) => c.key === res.crop)?.name_ar) || res.crop_name })} subtitle={<ApiText>{res.weather_source}</ApiText>} actions={
                <div className="flex flex-wrap gap-2">
                  <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `water-${res.analysis_id}.pdf`).catch((e2) => setErr(errorMessage(e2, t)))}>PDF</Button>
                  <Button variant="secondary" onClick={() => download('/api/reports/excel', `water-${res.analysis_id}.xlsx`, { method: 'post', data: { analysis_ids: [res.analysis_id] } }).catch((e2) => setErr(errorMessage(e2, t)))}>Excel</Button>
                </div>
              }>
                <div className="h-72" dir="ltr">
                  <ResponsiveContainer>
                    <ComposedChart data={res.daily}>
                      <CartesianGrid strokeDasharray="3 3" vertical={false} />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={40} />
                      <YAxis yAxisId="mm" label={{ value: t('mmDay'), angle: -90, position: 'insideLeft', fontSize: 12 }} />
                      <YAxis yAxisId="kc" orientation="right" domain={[0, 1.4]} label={{ value: 'Kc', angle: 90, position: 'insideRight', fontSize: 12 }} />
                      <Tooltip />
                      <Legend />
                      <Area yAxisId="mm" type="monotone" dataKey="etc_mm" name={t('etcSeries')} stroke="#15803d" fill="#bbf7d0" />
                      <Line yAxisId="mm" type="monotone" dataKey="et0_mm" name={t('et0Series')} stroke="#a16207" dot={false} strokeWidth={1.5} />
                      <Line yAxisId="kc" type="stepAfter" dataKey="kc" name="Kc" stroke="#6b7280" dot={false} strokeDasharray="4 3" />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </Card>
              <Notice kind="warn"><ApiText as="p">{res.caveats.join(' ')}</ApiText></Notice>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
