import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { STRINGS } from '../i18n/strings'

const I18nContext = createContext(null)

const stored = () => {
  const l = localStorage.getItem('ty_lang')
  return l === 'ar' || l === 'en' ? l : 'en'
}

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(stored)
  useEffect(() => {
    localStorage.setItem('ty_lang', lang)
    document.documentElement.lang = lang
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
    document.title = lang === 'ar' ? 'تيرا ييلد 2 · الذكاء الزراعي للمملكة' : 'TerraYeld 2 · Agricultural Intelligence for Saudi Arabia'
    document.querySelector('meta[name="description"]')?.setAttribute('content', STRINGS[lang].metaDescription)
  }, [lang])
  const t = useCallback((k, vars) => {
    let s = STRINGS[lang][k] ?? STRINGS.en[k] ?? k
    if (vars) for (const [name, v] of Object.entries(vars)) s = s.replaceAll(`{${name}}`, v ?? '')
    return s
  }, [lang])
  // Western digits and the Gregorian calendar in both languages, so numbers
  // and dates read the same as in the PDF and Excel reports.
  const locale = lang === 'ar' ? 'ar-SA-u-nu-latn-ca-gregory' : 'en-GB'
  const date = useCallback((d, withTime = false) => {
    const x = new Date(d)
    return withTime ? x.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' }) : x.toLocaleDateString(locale, { dateStyle: 'medium' })
  }, [locale])
  // Region label in the current language, e.g. "Qassim (Centre)" or "القصيم (الوسطى)".
  const regionLabel = useCallback((r) => {
    if (!r) return ''
    const name = lang === 'ar' ? r.name_ar || r.name : r.name
    return r.zone ? `${name} (${t(`zone_${r.zone}`)})` : name
  }, [lang, t])
  const regionName = useCallback((r) => (r ? (lang === 'ar' ? r.name_ar || r.name : r.name) : ''), [lang])
  return <I18nContext.Provider value={{ lang, setLang, t, locale, date, regionLabel, regionName }}>{children}</I18nContext.Provider>
}

export const useI18n = () => useContext(I18nContext)
