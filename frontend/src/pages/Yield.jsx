import { useState } from 'react'
import LocationFields from '../components/LocationFields'
import { ApiText, Button, Card, Field, Input, Notice, Select, Stat, fmt } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { QASSIM } from '../maps/BaseMap'
import { api, download, errorMessage } from '../services/api'

const CROP_KEYS = ['wheat', 'barley', 'date_palm', 'tomato', 'potato', 'onion']

export default function Yield() {
  const { t, regionLabel, regionName } = useI18n()
  const nextYear = new Date().getFullYear() + 1
  const model = useApi('/api/yield/model')
  const [loc, setLoc] = useState(QASSIM)
  const [f, setF] = useState({ crop: 'wheat', area_ha: 10, harvest_year: '', soil_ece: '', region: '', palms: '' })
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  const run = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try {
      const body = { crop: f.crop, area_ha: Number(f.area_ha), latitude: loc[0], longitude: loc[1], harvest_year: f.harvest_year ? Number(f.harvest_year) : null, soil_ece: f.soil_ece === '' ? null : Number(f.soil_ece), region: f.region || null, palms: f.crop === 'date_palm' && f.palms !== '' ? Number(f.palms) : null }
      setRes((await api.post('/api/yield/predict', body)).data)
    } catch (e2) { setErr(errorMessage(e2, t)) } finally { setBusy(false) }
  }

  const trained = model.data?.trained
  const regionOptions = [{ value: '', label: t('nearestRegion') }, ...(model.data?.regions || []).map((r) => ({ value: r.name, label: regionLabel(r) }))]
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('yield')}</h1>
      {model.error && <Notice kind="error">{model.error}</Notice>}
      {model.data && !trained && (
        <Notice kind="warn">{t('yieldNotTrained')}</Notice>
      )}
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title={t('field')} className="lg:col-span-2">
          <form onSubmit={run} className="space-y-4">
            <LocationFields value={loc} onChange={setLoc} height={200} />
            <div className="grid grid-cols-2 gap-3">
              <Field label={t('crop')}><Select value={f.crop} onChange={set('crop')} options={CROP_KEYS.map((value) => ({ value, label: t(`crop_${value}`) }))} /></Field>
              <Field label={t('areaHa')}><Input type="number" step="0.1" min="0.1" required value={f.area_ha} onChange={set('area_ha')} /></Field>
              <Field label={t('harvestYear')} hint={t('harvestHint')}><Input type="number" min="2001" max="2100" placeholder={String(nextYear)} value={f.harvest_year} onChange={set('harvest_year')} /></Field>
              <Field label={t('soilEceShort')} hint={t('salinityAdj')}><Input type="number" step="0.1" min="0" max="60" value={f.soil_ece} onChange={set('soil_ece')} /></Field>
              {f.crop === 'date_palm' && (
                <Field label={t('palms')} hint={t('palmsHint')}><Input type="number" step="1" min="1" value={f.palms} onChange={set('palms')} /></Field>
              )}
            </div>
            <Field label={t('region')} hint={t('regionsHint')}><Select value={f.region} onChange={set('region')} options={regionOptions} /></Field>
            <Button type="submit" loading={busy} disabled={!trained} className="w-full">{busy ? t('running') : t('run')}</Button>
          </form>
        </Card>
        <div className="space-y-4 lg:col-span-3">
          {err && <Notice kind="error">{err}</Notice>}
          {res && (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <Stat label={t('expectedYield')} value={`${res.yield_t_ha} t/ha`} hint={t('rangeTha', { p: Math.round(res.interval_coverage * 100), a: res.interval_t_ha[0], b: res.interval_t_ha[1] })} />
                <Stat label={t('expectedProd')} value={`${fmt(res.production_t, 1)} t`} hint={res.production_basis === 'palms'
                  ? t('rangeProdPalms', { a: fmt(res.production_interval_t[0], 1), b: fmt(res.production_interval_t[1], 1), n: fmt(res.per_palm.palms) })
                  : t('rangeProd', { a: fmt(res.production_interval_t[0], 1), b: fmt(res.production_interval_t[1], 1), ha: res.area_ha })} />
                <Stat label={t('regionLabel', { r: regionName(res.region) })} value={`× ${res.region.factor}`} hint={`${t('national', { v: res.national_yield_t_ha })}${res.salinity_adjustment !== 1 ? ` · ${t('salinityX', { v: res.salinity_adjustment })}` : ''}`} />
              </div>
              {res.per_palm && (
                <Card title={t('perPalmTitle')}>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <Stat label={t('perPalm', { y: res.per_palm.year })} value={`${res.per_palm.kg_per_palm} kg`} hint={t('perPalmRange', { a: res.per_palm.interval_kg[0], b: res.per_palm.interval_kg[1], v: res.per_palm.national_kg_per_palm })} />
                    {res.per_palm.yield_t_ha_from_palms != null && (
                      <Stat label={t('yieldFromPalms')} value={`${res.per_palm.yield_t_ha_from_palms} t/ha`} hint={t('yieldFromPalmsHint')} />
                    )}
                  </div>
                  <p className="mt-3 text-xs text-gray-500"><ApiText>{res.per_palm.method}</ApiText></p>
                </Card>
              )}
              <Card title={t('drivers')} subtitle={<bdi>{res.model.name} · {res.model.version}</bdi>} actions={
                res.analysis_id && <Button variant="secondary" onClick={() => download(`/api/reports/${res.analysis_id}/pdf`, `yield-${res.analysis_id}.pdf`).catch((e2) => setErr(errorMessage(e2, t)))}>PDF</Button>
              }>
                <ul className="space-y-2 text-sm">
                  {res.important_factors.map((x) => (
                    <li key={x.feature} className="flex justify-between gap-2"><bdi>{x.feature}</bdi><span className="tabular-nums text-gray-500">{x.importance}</span></li>
                  ))}
                </ul>
                {res.model.test_metrics && (
                  <p className="mt-3 text-xs text-gray-500">{t('heldOut', { mae: res.model.test_metrics.mae, base: res.model.baseline_test_metrics ? t('vsBaseline', { v: res.model.baseline_test_metrics.mae }) : '', r2: res.model.test_metrics.r2, n: res.model.test_metrics.n })}</p>
                )}
              </Card>
              <Notice kind="warn"><ApiText as="p">{res.caveats.join(' ')}</ApiText></Notice>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
