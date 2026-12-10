import { BarChart3, Droplets, MapPin, Sprout } from 'lucide-react'
import { Link } from 'react-router-dom'
import { CircleMarker, Popup } from 'react-leaflet'
import { Card, Notice, Stat, fmt } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import BaseMap from '../maps/BaseMap'

const KIND_LABEL = { recommendation: 'Crop recommendation', water: 'Water requirement', yield: 'Yield prediction', land: 'Land analysis' }
const KIND_LINK = { recommendation: '/app/crops', water: '/app/water', yield: '/app/yield', land: '/app/land' }

export default function Dashboard() {
  const { t } = useI18n()
  const { data, error, loading } = useApi('/api/dashboard/summary')
  if (loading) return <p className="text-gray-500">Loading…</p>
  if (error) return <Notice kind="error">{error}</Notice>
  const a = data.analyses || {}
  const total = Object.values(a).reduce((s, n) => s + n, 0)
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('dashboard')}</h1>
      {!data.yield_model && (
        <Notice kind="warn">The yield model has not been trained on real data yet, so yield prediction is unavailable. Water, crop and land analyses work now.</Notice>
      )}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat icon={MapPin} label="Registered farms" value={data.farms} hint={`${fmt(data.farm_area_ha, 1)} ha in total`} />
        <Stat icon={BarChart3} label="Analyses run" value={total} hint={`${a.yield || 0} yield · ${a.land || 0} land`} />
        <Stat icon={Sprout} label="Avg. top suitability" value={data.avg_top_suitability != null ? `${fmt(data.avg_top_suitability)} / 100` : '—'} hint={`${a.recommendation || 0} recommendations`} />
        <Stat icon={Droplets} label="Avg. gross irrigation" value={data.avg_gross_irrigation_m3_ha ? `${fmt(data.avg_gross_irrigation_m3_ha)} m³/ha` : '—'} hint={`${a.water || 0} water estimates`} />
      </div>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title="Your locations" className="lg:col-span-3">
          <BaseMap height={340}>
            {data.farm_points.map((f) => (
              <CircleMarker key={`f${f.id}`} center={[f.latitude, f.longitude]} radius={8} pathOptions={{ color: '#fff', fillColor: '#15803d', fillOpacity: 1 }}>
                <Popup>{f.name}</Popup>
              </CircleMarker>
            ))}
            {data.recent.filter((r) => r.latitude).map((r) => (
              <CircleMarker key={`a${r.id}`} center={[r.latitude, r.longitude]} radius={5} pathOptions={{ color: '#a16207', fillOpacity: 0.8 }}>
                <Popup>{r.title}</Popup>
              </CircleMarker>
            ))}
          </BaseMap>
        </Card>
        <div className="space-y-6 lg:col-span-2">
          <Card title="Most recommended crops">
            {data.top_recommended_crops.length ? (
              <ul className="space-y-2 text-sm">
                {data.top_recommended_crops.map(([name, n]) => (
                  <li key={name} className="flex justify-between"><span>{name}</span><span className="text-gray-500">{n}×</span></li>
                ))}
              </ul>
            ) : <p className="text-sm text-gray-500">Run a <Link className="text-forest-800 underline" to="/app/crops">crop recommendation</Link> to see results here.</p>}
          </Card>
          <Card title="Recent analyses">
            {data.recent.length ? (
              <ul className="divide-y divide-gray-100 text-sm">
                {data.recent.map((r) => (
                  <li key={r.id} className="py-2">
                    <Link to={KIND_LINK[r.kind]} className="font-medium text-gray-800 hover:text-forest-800">{r.title}</Link>
                    <div className="text-xs text-gray-500">{KIND_LABEL[r.kind]} · {new Date(r.created_at).toLocaleString()}</div>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-gray-500">No analyses yet.</p>}
          </Card>
        </div>
      </div>
    </div>
  )
}
