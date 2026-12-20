import { useI18n } from '../hooks/useI18n'
import BaseMap from '../maps/BaseMap'
import { Field, Input } from './ui'

export default function LocationFields({ value, onChange, height = 260, focus, children }) {
  const { t } = useI18n()
  const [lat, lon] = value
  return (
    <div className="space-y-3">
      <BaseMap picked={value} onPick={onChange} height={height} center={value} focus={focus}>
        {children}
      </BaseMap>
      <p className="text-xs text-gray-500">{t('pickOnMap')}</p>
      <div className="grid grid-cols-2 gap-3">
        <Field label={t('latitude')}>
          <Input type="number" step="0.0001" value={lat} onChange={(e) => onChange([+e.target.value, lon])} />
        </Field>
        <Field label={t('longitude')}>
          <Input type="number" step="0.0001" value={lon} onChange={(e) => onChange([lat, +e.target.value])} />
        </Field>
      </div>
    </div>
  )
}
