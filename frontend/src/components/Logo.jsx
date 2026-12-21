import { useId } from 'react'
import { useI18n } from '../hooks/useI18n'

// TerraYeld brand mark: a sprout rising from furrowed Saudi soil at sunrise.
// The same drawing is public/favicon.svg and the source of the PNG icons.
export function LogoMark({ size = 32, className = '' }) {
  const id = useId().replace(/:/g, '')
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} className={className} aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`${id}bg`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#15803d" /><stop offset="1" stopColor="#0f3d22" /></linearGradient>
        <clipPath id={`${id}clip`}><rect width="64" height="64" rx="14" /></clipPath>
      </defs>
      <g clipPath={`url(#${id}clip)`}>
        <rect width="64" height="64" fill={`url(#${id}bg)`} />
        <circle cx="47" cy="17" r="7.5" fill="#f5b72e" />
        <path d="M-2 49 Q32 36 66 49 V66 H-2 Z" fill="#a16207" />
        <path d="M-2 49 Q32 36 66 49" fill="none" stroke="#e9c46a" strokeWidth="2.5" />
        <path d="M8 59 Q32 49 56 59" fill="none" stroke="#e9c46a" strokeWidth="2.5" strokeLinecap="round" />
      </g>
      <path d="M32 43 V29" stroke="#dcfce7" strokeWidth="3.4" strokeLinecap="round" />
      <path d="M32 32 C31.5 22 37 16.5 46.5 14.5 C46.5 24.5 41 31 32 32 Z" fill="#4ade80" />
      <path d="M32 36.5 C32 28.5 26.5 24 18 23 C18 31 23.5 36.5 32 36.5 Z" fill="#bbf7d0" />
    </svg>
  )
}

// Mark + wordmark. tone="light" for dark backgrounds (the app sidebar).
export default function Logo({ size = 32, tone = 'dark', className = '' }) {
  const { t } = useI18n()
  const name = tone === 'light' ? 'text-white' : 'text-forest-900'
  const accent = tone === 'light' ? 'text-amber-300' : 'text-earth-500'
  const [word, version] = splitBrand(t('brand'))
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <LogoMark size={size} />
      <span className={`text-lg font-bold tracking-tight ${name}`}>
        {word}{version && <span className={`ms-1 ${accent}`}>{version}</span>}
      </span>
    </span>
  )
}

function splitBrand(brand) {
  const m = brand.match(/^(.*\S)\s+(\d+)$/)
  return m ? [m[1], m[2]] : [brand, null]
}
