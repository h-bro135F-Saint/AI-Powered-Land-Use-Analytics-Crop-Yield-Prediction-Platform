import { Leaf } from 'lucide-react'
import { Fragment } from 'react'
import { Link } from 'react-router-dom'
import guideAr from '../guide/guide.ar.md?raw'
import guideEn from '../guide/guide.en.md?raw'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'

// Inline markdown: **bold** and bare emails/coordinates kept left-to-right.
function inline(text) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith('**') ? <strong key={i}>{part.slice(2, -2)}</strong> : <Fragment key={i}>{part}</Fragment>,
  )
}

// A small renderer for the guide's own markdown: headings, paragraphs,
// numbered and bulleted lists, and tables. Enough for this file only.
function renderMarkdown(md) {
  const lines = md.split('\n')
  const out = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    if (!line.trim()) { i++; continue }
    if (line.startsWith('# ')) { out.push(<h1 key={i} className="text-2xl font-semibold text-forest-900">{line.slice(2)}</h1>); i++; continue }
    if (line.startsWith('## ')) {
      const text = line.slice(3)
      out.push(<h2 key={i} id={text} className="pt-4 text-lg font-semibold text-forest-900">{text}</h2>)
      i++
      continue
    }
    if (line.startsWith('|')) {
      const rows = []
      while (i < lines.length && lines[i].startsWith('|')) {
        if (!/^\|[-| ]+\|$/.test(lines[i])) rows.push(lines[i].slice(1, -1).split('|').map((c) => c.trim()))
        i++
      }
      const [head, ...body] = rows
      out.push(
        <div key={`t${i}`} className="overflow-x-auto">
          <table className="w-full text-xs sm:text-sm">
            <thead><tr className="border-b border-gray-200 text-start">{head.map((c, j) => <th key={j} className="px-2 py-1.5 text-start font-medium text-gray-700">{inline(c)}</th>)}</tr></thead>
            <tbody>{body.map((r, k) => <tr key={k} className="border-b border-gray-100">{r.map((c, j) => <td key={j} className="px-2 py-1.5 text-gray-700"><bdi>{inline(c)}</bdi></td>)}</tr>)}</tbody>
          </table>
        </div>,
      )
      continue
    }
    const ordered = /^\d+\. /.test(line)
    if (ordered || line.startsWith('* ')) {
      const items = []
      while (i < lines.length && (ordered ? /^\d+\. /.test(lines[i]) : lines[i].startsWith('* '))) {
        items.push(lines[i].replace(ordered ? /^\d+\. / : /^\* /, ''))
        i++
      }
      const Tag = ordered ? 'ol' : 'ul'
      out.push(<Tag key={`l${i}`} className={`space-y-1 ps-6 text-gray-700 ${ordered ? 'list-decimal' : 'list-disc'}`}>{items.map((it, k) => <li key={k}>{inline(it)}</li>)}</Tag>)
      continue
    }
    const para = []
    while (i < lines.length && lines[i].trim() && !/^(#|\||\* |\d+\. )/.test(lines[i])) { para.push(lines[i]); i++ }
    out.push(<p key={`p${i}`} className="leading-relaxed text-gray-700">{inline(para.join(' '))}</p>)
  }
  return out
}

export default function Guide({ standalone = false }) {
  const { t, lang, setLang } = useI18n()
  const { user } = useAuth()
  const body = (
    <article className="mx-auto max-w-3xl space-y-3 rounded-2xl bg-white p-4 shadow-sm md:p-8">
      {renderMarkdown(lang === 'ar' ? guideAr : guideEn)}
    </article>
  )
  if (!standalone) return body
  return (
    <div className="min-h-full bg-forest-50">
      <header className="flex items-center justify-between px-4 py-3 md:px-8">
        <Link to="/" className="flex items-center gap-2 text-lg font-semibold text-forest-900"><Leaf className="text-forest-600" /> {t('brand')}</Link>
        <div className="flex items-center gap-3 text-sm">
          <button className="rounded-md border border-gray-300 bg-white px-2 py-1" onClick={() => setLang(lang === 'en' ? 'ar' : 'en')}>{lang === 'en' ? 'العربية' : 'English'}</button>
          <Link to={user ? '/app' : '/login'} className="font-medium text-forest-800">{user ? t('dashboard') : t('login')}</Link>
        </div>
      </header>
      <main className="p-4 md:p-8">{body}</main>
    </div>
  )
}
