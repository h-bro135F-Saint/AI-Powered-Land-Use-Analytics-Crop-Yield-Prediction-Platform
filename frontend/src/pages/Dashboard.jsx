import { BarChart3, Droplets, MapPin, Sprout } from 'lucide-react'
import { Link } from 'react-router-dom'
import { CircleMarker, Popup } from 'react-leaflet'
import { Card, Notice, Stat, fmt } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import BaseMap from '../maps/BaseMap'

const KIND_LINK = { recommendation: '/app/crops', water: '/app/water', yield: '/app/yield', land: '/app/land' }

export default function Dashboard() {
  const { t, date } = useI18n()
  const { data, error, loading } = useApi('/api/dashboard/summary')
  if (loading) return <p className="text-gray-500">{t('loading')}</p>
  if (error) return <Notice kind="error">{error}</Notice>
  const a = data.analyses || {}
  const total = Object.values(a).reduce((s, n) => s + n, 0)
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('dashboard')}</h1>
      {!data.yield_model && <Notice kind="warn">{t('yieldUntrained')}</Notice>}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat icon={MapPin} label={t('registeredFarms')} value={data.farms} hint={t('haTotal', { n: fmt(data.farm_area_ha, 1) })} />
        <Stat icon={BarChart3} label={t('analysesRun')} value={total} hint={t('yieldLand', { y: a.yield || 0, l: a.land || 0 })} />
        <Stat icon={Sprout} label={t('avgTopSuit')} value={data.avg_top_suitability != null ? `${fmt(data.avg_top_suitability)} / 100` : '—'} hint={t('nRecs', { n: a.recommendation || 0 })} />
        <Stat icon={Droplets} label={t('avgGross')} value={data.avg_gross_irrigation_m3_ha ? `${fmt(data.avg_gross_irrigation_m3_ha)} m³/ha` : '—'} hint={t('nWater', { n: a.water || 0 })} />
      </div>
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title={t('yourLocations')} className="lg:col-span-3">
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
          <Card title={t('mostRecommended')}>
            {data.top_recommended_crops.length ? (
              <ul className="space-y-2 text-sm">
                {data.top_recommended_crops.map(([name, n]) => (
                  <li key={name} className="flex justify-between gap-2"><span>{name}</span><span className="text-gray-500">{n}×</span></li>
                ))}
              </ul>
            ) : <p className="text-sm text-gray-500"><Link className="text-forest-800 underline" to="/app/crops">{t('runARec')}</Link></p>}
          </Card>
          <Card title={t('recentAnalyses')}>
            {data.recent.length ? (
              <ul className="divide-y divide-gray-100 text-sm">
                {data.recent.map((r) => (
                  <li key={r.id} className="py-2">
                    <Link to={KIND_LINK[r.kind]} className="font-medium text-gray-800 hover:text-forest-800"><bdi>{r.title}</bdi></Link>
                    <div className="text-xs text-gray-500">{t(`kind_${r.kind}`)} · {date(r.created_at, true)}</div>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-gray-500">{t('noAnalyses')}</p>}
          </Card>
        </div>
      </div>
    </div>
  )
}
