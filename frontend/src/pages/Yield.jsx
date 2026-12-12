import { useState } from 'react'
import LocationFields from '../components/LocationFields'
import { Button, Card, Field, Input, Notice, Select, Stat, fmt } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { QASSIM } from '../maps/BaseMap'
import { api, download, errorMessage } from '../services/api'

const ZONES = { central: 'Centre', east: 'East', west: 'West', north: 'North', south: 'South' }

const CROPS = [['wheat', 'Wheat'], ['barley', 'Barley'], ['date_palm', 'Date palm'], ['tomato', 'Tomato'], ['potato', 'Potato'], ['onion', 'Onion']].map(([value, label]) => ({ value, label }))

export default function Yield() {
  const { t } = useI18n()
  const model = useApi('/api/yield/model')
  const [loc, setLoc] = useState(QASSIM)
  const [f, setF] = useState({ crop: 'wheat', area_ha: 10, harvest_year: '', soil_ece: '', region: '' })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      const body = { crop: f.crop, area_ha: Number(f.area_ha), latitude: loc[0], longitude: loc[1], harvest_year: f.harvest_year ? Number(f.harvest_year) : null, soil_ece: f.soil_ece === '' ? null : Number(f.soil_ece), region: f.region || null }
      setRes((await api.post('/api/yield/predict', body)).data)
    } catch (e2) { setErr(errorMessage(e2)) } finally { setBusy(false) }
  }

  const trained = model.data?.trained
  const regionOptions = [{ value: '', label: 'Nearest to the map point' }, ...(model.data?.regions || []).map((r) => ({ value: r.name, label: `${r.name} · ${r.name_ar} (${ZONES[r.zone] || r.zone})` }))]
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('yield')}</h1>
      {model.data && !trained && (
        <Notice kind="warn">
          The yield model has not been trained yet, so predictions are switched off rather than guessed. An administrator trains it by running the
          FAOSTAT and NASA POWER download scripts and <code>machine-learning/yield_prediction/train.py</code>.
        </Notice>
      )}
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title="Field" className="lg:col-span-2">
          <form onSubmit={run} className="space-y-4">
            <LocationFields value={loc} onChange={setLoc} height={200} />
            <div className="grid grid-cols-2 gap-3">
              <Field label="Crop"><Select value={f.crop} onChange={set('crop')} options={CROPS} /></Field>
              <Field label="Area (ha)"><Input type="number" step="0.1" min="0.1" required value={f.area_ha} onChange={set('area_ha')} /></Field>
              <Field label="Harvest year" hint="Default: next season"><Input type="number" value={f.harvest_year} onChange={set('harvest_year')} /></Field>
              <Field label="Soil ECe (dS/m)" hint="Optional salinity adjustment"><Input type="number" step="0.1" value={f.soil_ece} onChange={set('soil_ece')} /></Field>
            </div>
            <Field label="Region" hint="All 13 regions: centre, east, west, north and south"><Select value={f.region} onChange={set('region')} options={regionOptions} /></Field>
            <Button type="submit" loading={busy} disabled={!trained} className="w-full">{busy ? t('running') : t('run')}</Button>
          </form>
        </Card>
        <div className="space-y-4 lg:col-span-3">
          {err && <Notice kind="error">{err}</Notice>}
          {res && (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <Stat label="Expected yield" value={`${res.yield_t_ha} t/ha`} hint={`${Math.round(res.interval_coverage * 100)}% range ${res.interval_t_ha[0]}–${res.interval_t_ha[1]} t/ha`} />
                <Stat label="Expected production" value={`${fmt(res.production_t, 1)} t`} hint={`range ${fmt(res.production_interval_t[0], 1)}–${fmt(res.production_interval_t[1], 1)} t on ${res.area_ha} ha`} />
                <Stat label={`Region: ${res.region.name}`} value={`× ${res.region.factor}`} hint={`national ${res.national_yield_t_ha} t/ha${res.salinity_adjustment !== 1 ? ` · salinity × ${res.salinity_adjustment}` : ''}`} />
              </div>
              <Card title="What drives this estimate" subtitle={`${res.model.name} · ${res.model.version}`} actions={
                res.analysis_id && <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `yield-${res.analysis_id}.pdf`)}>PDF</Button>
              }>
                <ul className="space-y-2 text-sm">
                  {res.important_factors.map((x) => (
                    <li key={x.feature} className="flex justify-between"><span>{x.feature}</span><span className="tabular-nums text-gray-500">{x.importance}</span></li>
                  ))}
                </ul>
                {res.model.test_metrics && (
                  <p className="mt-3 text-xs text-gray-500">Held-out test: MAE {res.model.test_metrics.mae} t/ha{res.model.baseline_test_metrics ? ` vs ${res.model.baseline_test_metrics.mae} for last year’s yield` : ""}, R² {res.model.test_metrics.r2} ({res.model.test_metrics.n} seasons).</p>
                )}
              </Card>
              <Notice kind="warn">{res.caveats.join(' ')}</Notice>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
