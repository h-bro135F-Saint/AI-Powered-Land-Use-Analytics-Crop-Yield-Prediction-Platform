import { createContext, useContext, useEffect, useState } from 'react'

const STRINGS = {
  en: {
    brand: 'TerraYeld 2',
    dashboard: 'Dashboard', land: 'Land Analysis', crops: 'Crop Recommendation', yield: 'Yield Prediction',
    water: 'Water Analytics', map: 'Map Explorer', reports: 'Reports', settings: 'Settings',
    login: 'Log in', register: 'Create account', logout: 'Log out', email: 'Email', password: 'Password', fullName: 'Full name',
    run: 'Run analysis', running: 'Working…', save: 'Save', latitude: 'Latitude', longitude: 'Longitude',
    pickOnMap: 'Click the map to pick a location', disclaimer: 'Estimates are decision support with uncertainty, not a certified assessment.',
    heroTitle: 'Agricultural intelligence for Saudi land',
    heroText: 'Check land suitability, rank crops, estimate yield and plan irrigation water with open satellite, weather and agricultural data. Covers all 13 Saudi regions.',
    getStarted: 'Get started', language: 'Language',
  },
  ar: {
    brand: 'تيرا ييلد 2',
    dashboard: 'لوحة التحكم', land: 'تحليل الأرض', crops: 'توصية المحاصيل', yield: 'توقع الإنتاج',
    water: 'تحليل المياه', map: 'مستكشف الخريطة', reports: 'التقارير', settings: 'الإعدادات',
    login: 'تسجيل الدخول', register: 'إنشاء حساب', logout: 'تسجيل الخروج', email: 'البريد الإلكتروني', password: 'كلمة المرور', fullName: 'الاسم الكامل',
    run: 'تشغيل التحليل', running: 'جارٍ العمل…', save: 'حفظ', latitude: 'خط العرض', longitude: 'خط الطول',
    pickOnMap: 'انقر على الخريطة لاختيار الموقع', disclaimer: 'التقديرات أداة مساعدة للقرار وتحمل قدراً من عدم اليقين، وليست تقييماً معتمداً.',
    heroTitle: 'ذكاء زراعي للأراضي السعودية',
    heroText: 'قيّم ملاءمة الأرض، ورتّب المحاصيل، وقدّر الإنتاج، وخطط لمياه الري باستخدام بيانات الأقمار الصناعية والطقس والإحصاءات الزراعية المفتوحة. يغطي مناطق المملكة الثلاث عشرة.',
    getStarted: 'ابدأ الآن', language: 'اللغة',
  },
}

const I18nContext = createContext(null)

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(localStorage.getItem('ty_lang') || 'en')
  useEffect(() => {
    localStorage.setItem('ty_lang', lang)
    document.documentElement.lang = lang
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
  }, [lang])
  const t = (k) => STRINGS[lang][k] ?? STRINGS.en[k] ?? k
  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>
}

export const useI18n = () => useContext(I18nContext)
