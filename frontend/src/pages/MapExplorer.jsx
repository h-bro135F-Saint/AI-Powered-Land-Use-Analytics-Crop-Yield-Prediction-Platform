import { useState } from 'react'
import { CircleMarker, Popup } from 'react-leaflet'
import { Button, Card, Field, Input, Notice } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import BaseMap from '../maps/BaseMap'
import { api, errorMessage } from '../services/api'

const KIND_COLOUR = { recommendation: '#15803d', water: '#2563eb', yield: '#a16207', land: '#7c3aed' }

export default function MapExplorer() {
  const { t, date } = useI18n()
  const analyses = useApi('/api/analyses')
  const farms = useApi('/api/farms')
  const loadErr = analyses.error || farms.error
  const [picked, setPicked] = useState(null)
  const [name, setName] = useState('')
  const [area, setArea] = useState('')
  const [err, setErr] = useState(null)

  const addFarm = async (e) => {
    e.preventDefault()
    try {
      await api.post('/api/farms', { farm_name: name, area_hectares: area ? Number(area) : null, latitude: picked[0], longitude: picked[1], location_name: null })
      setName(''); setArea(''); setPicked(null); setErr(null)
      farms.reload()
    } catch (e2) { setErr(errorMessage(e2, t)) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('map')}</h1>
      {loadErr && <Notice kind="error">{loadErr}</Notice>}
      <div className="grid gap-6 lg:grid-cols-4">
        <Card className="lg:col-span-3">
          <BaseMap height={480} onPick={setPicked} picked={picked}>
            {(farms.data || []).map((f) => (
              <CircleMarker key={`f${f.id}`} center={[f.latitude, f.longitude]} radius={9} pathOptions={{ color: '#fff', weight: 2, fillColor: '#14532d', fillOpacity: 1 }}>
                <Popup><b>{f.farm_name}</b>{f.location_name ? <><br />{f.location_name}</> : null}{f.area_hectares ? <><br />{f.area_hectares} ha</> : null}</Popup>
              </CircleMarker>
            ))}
            {(analyses.data || []).filter((a) => a.latitude != null).map((a) => (
              <CircleMarker key={`a${a.id}`} center={[a.latitude, a.longitude]} radius={5} pathOptions={{ color: KIND_COLOUR[a.kind], fillOpacity: 0.8 }}>
                <Popup><bdi>{a.title}</bdi><br />{date(a.created_at)}</Popup>
              </CircleMarker>
            ))}
          </BaseMap>
        </Card>
        <div className="space-y-4">
          <Card title={t('legend')}>
            <ul className="space-y-1 text-sm">
              <li className="flex items-center gap-2"><span className="h-3 w-3 rounded-full bg-forest-900" /> {t('farm')}</li>
              {Object.entries(KIND_COLOUR).map(([k, c]) => (
                <li key={k} className="flex items-center gap-2"><span className="h-3 w-3 rounded-full" style={{ background: c }} /> {t(`kind_${k}`)}</li>
              ))}
            </ul>
          </Card>
          <Card title={t('addFarm')} subtitle={t('clickToPlace')}>
            {err && <Notice kind="error">{err}</Notice>}
            <form onSubmit={addFarm} className="space-y-3">
              <Field label={t('name')}><Input required value={name} onChange={(e) => setName(e.target.value)} /></Field>
              <Field label={t('areaHa')}><Input type="number" step="0.1" value={area} onChange={(e) => setArea(e.target.value)} /></Field>
              <p className="text-xs text-gray-500">{picked ? `${picked[0]}, ${picked[1]}` : t('pickOnMap')}</p>
              <Button type="submit" disabled={!picked} className="w-full">{t('addFarm')}</Button>
            </form>
          </Card>
        </div>
      </div>
    </div>
  )
}
