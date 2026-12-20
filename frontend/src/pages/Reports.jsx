import { Download, Map as MapIcon, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Badge, Button, Card, Notice } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { api, download, errorMessage } from '../services/api'

const KIND = { recommendation: ['Crop recommendation', 'green'], water: ['Water requirement', 'lime'], yield: ['Yield prediction', 'amber'], land: ['Land analysis', 'gray'] }
const KIND_AR = { recommendation: 'توصية المحاصيل', water: 'الاحتياج المائي', yield: 'توقع الإنتاجية', land: 'تحليل استخدام الأراضي' }

// Reports download in the language the app is shown in.
const TEXT = {
  en: {
    saved: 'Saved analyses', savedSub: 'Download one as PDF, or tick several and export them together to Excel. Reports come in the language the app is shown in.',
    exportN: (n) => `Export ${n || ''} to Excel`, loading: 'Loading…', empty: 'No analyses yet. Run one from the menu and it will appear here.',
    title: 'Title', type: 'Type', created: 'Created', del: 'Delete', select: (t) => `Select ${t}`,
    regions: 'Saudi regions overview', regionsSub: 'Maps of all 13 regions with elevation, topsoil and regional wheat, barley and date palm yields.', regionsBtn: 'Download PDF',
  },
  ar: {
    saved: 'التحليلات المحفوظة', savedSub: 'نزّل أي تحليل بصيغة PDF، أو اختر عدة تحليلات وصدّرها معًا إلى Excel. تصدر التقارير بلغة التطبيق الحالية.',
    exportN: (n) => `تصدير ${n || ''} إلى Excel`, loading: 'جارٍ التحميل…', empty: 'لا توجد تحليلات بعد. شغّل تحليلًا من القائمة وسيظهر هنا.',
    title: 'العنوان', type: 'النوع', created: 'تاريخ الإنشاء', del: 'حذف', select: (t) => `اختيار ${t}`,
    regions: 'نظرة عامة على مناطق المملكة', regionsSub: 'خرائط المناطق الثلاث عشرة مع الارتفاع والتربة السطحية وإنتاجية القمح والشعير والنخيل في كل منطقة.', regionsBtn: 'تنزيل PDF',
  },
}

export default function Reports() {
  const { t, lang } = useI18n()
  const L = TEXT[lang] || TEXT.en
  const rl = lang === 'ar' ? 'ar' : 'en'
  const { data, error, loading, reload } = useApi('/api/analyses')
  const [sel, setSel] = useState([])
  const [err, setErr] = useState(null)
  const toggle = (id) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))
  const remove = async (id) => {
    try { await api.delete(`/api/analyses/${id}`); setSel((s) => s.filter((x) => x !== id)); reload() } catch (e) { setErr(errorMessage(e)) }
  }
  const excel = async () => {
    try { await download('/api/reports/excel', `terrayeld-analyses-${rl}.xlsx`, { method: 'post', data: { analysis_ids: sel, lang: rl } }) } catch (e) { setErr(errorMessage(e)) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('reports')}</h1>
      {(error || err) && <Notice kind="error">{error || err}</Notice>}
      <Card title={L.saved} subtitle={L.savedSub} actions={
        <Button variant="secondary" disabled={!sel.length} onClick={excel}>{L.exportN(sel.length)}</Button>
      }>
        {loading ? <p className="text-gray-500">{L.loading}</p> : !data?.length ? <p className="text-sm text-gray-500">{L.empty}</p> : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-start text-xs uppercase text-gray-500">
                <tr><th className="w-8 py-2" /><th className="py-2 text-start">{L.title}</th><th className="text-start">{L.type}</th><th className="text-start">{L.created}</th><th /></tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2"><input type="checkbox" checked={sel.includes(a.id)} onChange={() => toggle(a.id)} aria-label={L.select(a.title)} /></td>
                    <td className="py-2 font-medium">{a.title}</td>
                    <td><Badge tone={KIND[a.kind]?.[1]}>{(rl === 'ar' ? KIND_AR[a.kind] : KIND[a.kind]?.[0]) || a.kind}</Badge></td>
                    <td className="text-gray-500">{new Date(a.created_at).toLocaleString(rl === 'ar' ? 'ar-SA-u-nu-latn' : undefined)}</td>
                    <td className="whitespace-nowrap text-end">
                      <Button variant="ghost" onClick={() => download(`/api/reports/${a.id}/pdf?lang=${rl}`, `terrayeld-${a.kind}-${a.id}-${rl}.pdf`).catch((e) => setErr(errorMessage(e)))}><Download size={16} /> PDF</Button>
                      <Button variant="ghost" onClick={() => remove(a.id)} aria-label={L.del}><Trash2 size={16} /></Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <Card title={L.regions} subtitle={L.regionsSub} actions={
        <Button variant="secondary" onClick={() => download(`/api/reports/regions/pdf?lang=${rl}`, `terrayeld-regions-${rl}.pdf`).catch((e) => setErr(errorMessage(e)))}><MapIcon size={16} /> {L.regionsBtn}</Button>
      } />
    </div>
  )
}
