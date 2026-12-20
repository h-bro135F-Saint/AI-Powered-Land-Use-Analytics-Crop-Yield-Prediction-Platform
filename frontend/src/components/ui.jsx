import { AlertTriangle, Info, Loader2 } from 'lucide-react'

export function Card({ title, subtitle, actions, children, className = '' }) {
  return (
    <section className={`rounded-xl border border-gray-200 bg-white p-5 shadow-sm ${className}`}>
      {(title || actions) && (
        <header className="mb-4 flex items-start justify-between gap-3">
          <div>
            {title && <h2 className="text-base font-semibold text-gray-900">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-sm text-gray-500">{subtitle}</p>}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  )
}

export function Stat({ label, value, hint, icon: Icon }) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
      <div className="flex items-center gap-2 text-sm text-gray-500">
        {Icon && <Icon size={16} className="text-forest-700" />}
        {label}
      </div>
      <div className="mt-1 text-2xl font-semibold tabular-nums text-gray-900"><bdi dir="ltr">{value ?? '—'}</bdi></div>
      {hint && <div className="mt-0.5 text-xs text-gray-500">{hint}</div>}
    </div>
  )
}

export function Button({ children, loading, variant = 'primary', className = '', ...props }) {
  const styles = {
    primary: 'bg-forest-800 text-white hover:bg-forest-900 disabled:bg-forest-800/50',
    secondary: 'border border-gray-300 bg-white text-gray-800 hover:bg-gray-50',
    ghost: 'text-forest-800 hover:bg-forest-50',
  }
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${styles[variant]} ${className}`}
      disabled={loading || props.disabled}
      {...props}
    >
      {loading && <Loader2 size={16} className="animate-spin" />}
      {children}
    </button>
  )
}

export function Field({ label, hint, children }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium text-gray-700">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-gray-500">{hint}</span>}
    </label>
  )
}

const inputCls = 'w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm focus:border-forest-600 focus:outline-none focus:ring-2 focus:ring-forest-200'

export const Input = (props) => <input className={inputCls} {...props} />

export function Select({ options, ...props }) {
  return (
    <select className={inputCls} {...props}>
      {options.map((o) => (
        <option key={o.value} value={o.value}>{o.label}</option>
      ))}
    </select>
  )
}

export function Notice({ kind = 'info', children }) {
  const s = kind === 'error'
    ? 'border-red-200 bg-red-50 text-red-800'
    : kind === 'warn' ? 'border-amber-200 bg-amber-50 text-amber-900' : 'border-forest-200 bg-forest-50 text-forest-900'
  const Icon = kind === 'info' ? Info : AlertTriangle
  return (
    <div className={`flex gap-2 rounded-lg border px-3 py-2 text-sm ${s}`}>
      <Icon size={16} className="mt-0.5 shrink-0" />
      <div>{children}</div>
    </div>
  )
}

export function Badge({ children, tone = 'green' }) {
  const tones = {
    green: 'bg-forest-100 text-forest-900',
    lime: 'bg-lime-100 text-lime-900',
    amber: 'bg-amber-100 text-amber-900',
    orange: 'bg-orange-100 text-orange-900',
    red: 'bg-red-100 text-red-800',
    gray: 'bg-gray-100 text-gray-700',
  }
  return <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${tones[tone]}`}>{children}</span>
}

export const classTone = (c) =>
  ({ 'Highly Suitable': 'green', Suitable: 'lime', 'Moderately Suitable': 'amber', 'Low Suitability': 'orange', Unsuitable: 'red' })[c] || 'gray'

export const fmt = (n, d = 0) => (n == null ? '—' : Number(n).toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d }))

// Text that comes from the API in English (notes, caveats, data sources):
// keep it left-to-right inside the Arabic layout.
export function ApiText({ children, as: Tag = 'span', className = '' }) {
  return <Tag lang="en" dir="ltr" className={`text-start ${className}`}>{children}</Tag>
}

export function suitabilityLabel(t, c) {
  return t(`class_${c}`)
}
