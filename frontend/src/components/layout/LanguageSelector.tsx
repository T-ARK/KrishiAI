import { Globe } from 'lucide-react'
import { api, getToken } from '@/lib/api'
import { useAuth, type User } from '@/lib/auth'
import { SUPPORTED_LANGUAGE_OPTIONS, useI18n, type LanguageCode } from '@/lib/i18n'
import { cn } from '@/lib/utils'

export function LanguageSelector({ className }: { className?: string }) {
  const { language, setLanguage, t } = useI18n()
  const { setUserLocal } = useAuth()

  const handleChange = (nextLang: LanguageCode) => {
    setLanguage(nextLang, { explicit: true })
    if (getToken()) {
      api
        .put<User>('/api/auth/language', { preferred_language: nextLang })
        .then((updated) => setUserLocal(updated))
        .catch(() => {})
    }
  }

  return (
    <div className={cn('relative inline-flex items-center', className)}>
      <Globe className="pointer-events-none absolute left-2.5 h-4 w-4 text-slate-500 dark:text-slate-400" aria-hidden="true" />
      <select
        aria-label={t('common.language')}
        value={language}
        onChange={(e) => handleChange(e.target.value as LanguageCode)}
        className="h-9 max-w-[155px] cursor-pointer appearance-none truncate rounded-xl border border-slate-300 bg-white pl-8 pr-6 text-xs font-semibold text-slate-700 shadow-sm transition hover:border-emerald-700/40 focus:border-[#166534] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#166534] dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 sm:max-w-none sm:pr-7"
      >
        {SUPPORTED_LANGUAGE_OPTIONS.map((opt) => (
          <option key={opt.code} value={opt.code}>
            {opt.nativeName} ({opt.name})
          </option>
        ))}
      </select>
    </div>
  )
}
