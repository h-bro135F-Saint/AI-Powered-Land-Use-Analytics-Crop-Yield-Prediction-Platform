import { Download, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Badge, Button, Card, Notice } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { useI18n } from '../hooks/useI18n'
import { api, download, errorMessage } from '../services/api'

const KIND = { recommendation: ['Crop recommendation', 'green'], water: ['Water requirement', 'lime'], yield: ['Yield prediction', 'amber'], land: ['Land analysis', 'gray'] }

export default function Reports() {
  const { t } = useI18n()
  const { data, error, loading, reload } = useApi('/api/analyses')
  const [sel, setSel] = useState([])
  const [err, setErr] = useState(null)
  const toggle = (id) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))
  const remove = async (id) => {
    try { await api.delete(`/api/analyses/${id}`); setSel((s) => s.filter((x) => x !== id)); reload() } catch (e) { setErr(errorMessage(e)) }
  }
  const excel = async () => {
    try { await download('/api/reports/excel', 'terrayeld-analyses.xlsx', { method: 'post', data: { analysis_ids: sel } }) } catch (e) { setErr(errorMessage(e)) }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t('reports')}</h1>
      {(error || err) && <Notice kind="error">{error || err}</Notice>}
      <Card title="Saved analyses" subtitle="Download one as PDF, or tick several and export them together to Excel." actions={
        <Button variant="secondary" disabled={!sel.length} onClick={excel}>Export {sel.length || ''} to Excel</Button>
      }>
        {loading ? <p className="text-gray-500">Loading…</p> : !data?.length ? <p className="text-sm text-gray-500">No analyses yet. Run one from the menu and it will appear here.</p> : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-start text-xs uppercase text-gray-500">
                <tr><th className="w-8 py-2" /><th className="py-2 text-start">Title</th><th className="text-start">Type</th><th className="text-start">Created</th><th /></tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2"><input type="checkbox" checked={sel.includes(a.id)} onChange={() => toggle(a.id)} aria-label={`Select ${a.title}`} /></td>
                    <td className="py-2 font-medium">{a.title}</td>
                    <td><Badge tone={KIND[a.kind]?.[1]}>{KIND[a.kind]?.[0] || a.kind}</Badge></td>
                    <td className="text-gray-500">{new Date(a.created_at).toLocaleString()}</td>
                    <td className="whitespace-nowrap text-end">
                      <Button variant="ghost" onClick={() => download(`/api/reports/${a.id}/pdf`, `terrayeld-${a.kind}-${a.id}.pdf`)}><Download size={16} /> PDF</Button>
                      <Button variant="ghost" onClick={() => remove(a.id)} aria-label="Delete"><Trash2 size={16} /></Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
