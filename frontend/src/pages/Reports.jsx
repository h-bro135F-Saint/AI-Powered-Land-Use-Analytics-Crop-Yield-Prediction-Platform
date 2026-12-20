import { Download, Map as MapIcon, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Badge, Button, Card, Notice } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { api, download, errorMessage } from '../services/api'

const KIND_TONE = { recommendation: 'green', water: 'lime', yield: 'amber', land: 'gray' }

export default function Reports() {
  const { t, date, lang } = useI18n()
  const rl = lang === 'ar' ? 'ar' : 'en' // reports download in the app's language
  const { data, error, loading, reload } = useApi('/api/analyses')
  const [sel, setSel] = useState([])
  const [err, setErr] = useState(null)
  const toggle = (id) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))
  const remove = async (id) => {
    try { await api.delete(`/api/analyses/${id}`); setSel((s) => s.filter((x) => x !== id)); reload() } catch (e) { setErr(errorMessage(e, t)) }
  }
  const excel = async () => {
    try { await download('/api/reports/excel', `terrayeld-analyses-${rl}.xlsx`, { method: 'post', data: { analysis_ids: sel, lang: rl } }) } catch (e) { setErr(errorMessage(e, t)) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('reports')}</h1>
      {(error || err) && <Notice kind="error">{error || err}</Notice>}
      <Card title={t('savedAnalyses')} subtitle={t('savedHint')} actions={
        <Button variant="secondary" disabled={!sel.length} onClick={excel}>{t('exportExcel', { n: sel.length || '' }).replace(/\s+/g, ' ')}</Button>
      }>
        {loading ? <p className="text-gray-500">{t('loading')}</p> : !data?.length ? <p className="text-sm text-gray-500">{t('noAnalysesHint')}</p> : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-start text-xs uppercase text-gray-500">
                <tr><th className="w-8 py-2" /><th className="py-2 text-start">{t('title')}</th><th className="text-start">{t('type')}</th><th className="text-start">{t('created')}</th><th /></tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2"><input type="checkbox" checked={sel.includes(a.id)} onChange={() => toggle(a.id)} aria-label={t('select', { v: a.title })} /></td>
                    <td className="py-2 font-medium"><bdi>{a.title}</bdi></td>
                    <td className="whitespace-nowrap"><Badge tone={KIND_TONE[a.kind]}>{t(`kind_${a.kind}`)}</Badge></td>
                    <td className="whitespace-nowrap text-gray-500">{date(a.created_at, true)}</td>
                    <td className="whitespace-nowrap text-end">
                      <Button variant="ghost" onClick={() => download(`/api/reports/${a.id}/pdf?lang=${rl}`, `terrayeld-${a.kind}-${a.id}-${rl}.pdf`).catch((e) => setErr(errorMessage(e, t)))}><Download size={16} /> PDF</Button>
                      <Button variant="ghost" onClick={() => remove(a.id)} aria-label={t('delete')}><Trash2 size={16} /></Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <Card title={t('regionsOverview')} subtitle={t('regionsOverviewHint')} actions={
        <Button variant="secondary" onClick={() => download(`/api/reports/regions/pdf?lang=${rl}`, `terrayeld-regions-${rl}.pdf`).catch((e) => setErr(errorMessage(e, t)))}><MapIcon size={16} /> {t('downloadPdf')}</Button>
      } />
    </div>
  )
}
