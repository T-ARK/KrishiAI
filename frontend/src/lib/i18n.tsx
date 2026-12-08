import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'

import en from '@locales/en.json'
import hi from '@locales/hi.json'
import ml from '@locales/ml.json'
import ta from '@locales/ta.json'
import te from '@locales/te.json'
import kn from '@locales/kn.json'
import mr from '@locales/mr.json'
import bn from '@locales/bn.json'
import pa from '@locales/pa.json'
import gu from '@locales/gu.json'

export type LanguageCode = 'en' | 'hi' | 'ml' | 'ta' | 'te' | 'kn' | 'mr' | 'bn' | 'pa' | 'gu'

export interface LanguageOption {
  code: LanguageCode
  name: string
  nativeName: string
  speechLocale: string
  completeness: 'complete' | 'structured'
}

const LANG_STORAGE_KEY = 'krishiai_lang'
const LANG_EXPLICIT_KEY = 'krishiai_lang_explicit'

const LOCALE_BUNDLES: Record<LanguageCode, Record<string, any>> = {
  en,
  hi,
  ml,
  ta,
  te,
  kn,
  mr,
  bn,
  pa,
  gu,
}

export const SUPPORTED_LANGUAGE_OPTIONS: LanguageOption[] = (
  Object.keys(LOCALE_BUNDLES) as LanguageCode[]
).map((code) => ({
  code,
  name: LOCALE_BUNDLES[code]._meta?.name ?? code.toUpperCase(),
  nativeName: LOCALE_BUNDLES[code]._meta?.nativeName ?? code.toUpperCase(),
  speechLocale: LOCALE_BUNDLES[code]._meta?.speechLocale ?? 'en-IN',
  completeness: (LOCALE_BUNDLES[code]._meta?.completeness ?? 'complete') as 'complete' | 'structured',
}))

export function isValidLanguageCode(code: string | null | undefined): code is LanguageCode {
  return Boolean(code && LOCALE_BUNDLES[code as LanguageCode])
}

export function hasExplicitLanguageSelection(): boolean {
  try {
    return localStorage.getItem(LANG_EXPLICIT_KEY) === '1' && isValidLanguageCode(localStorage.getItem(LANG_STORAGE_KEY))
  } catch {
    return false
  }
}

export function getStoredLanguage(): LanguageCode {
  try {
    const saved = localStorage.getItem(LANG_STORAGE_KEY)
    return isValidLanguageCode(saved) ? saved : 'en'
  } catch {
    return 'en'
  }
}

function resolvePath(obj: Record<string, any>, path: string): any {
  return path
    .split('.')
    .reduce((acc: any, key: string) => (acc && acc[key] !== undefined ? acc[key] : undefined), obj)
}

interface I18nContextValue {
  language: LanguageCode
  setLanguage: (code: LanguageCode, options?: { explicit?: boolean }) => void
  t: (path: string, fallback?: string) => string
  tArray: <T = any>(path: string) => T[]
  currentLanguageMeta: LanguageOption
}

const I18nContext = createContext<I18nContextValue | null>(null)

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguageState] = useState<LanguageCode>(() => getStoredLanguage())

  useEffect(() => {
    document.documentElement.lang = language
  }, [language])

  const setLanguage = useCallback(
    (code: LanguageCode, options?: { explicit?: boolean }) => {
      const valid: LanguageCode = isValidLanguageCode(code) ? code : 'en'
      try {
        localStorage.setItem(LANG_STORAGE_KEY, valid)
        if (options?.explicit !== false) {
          localStorage.setItem(LANG_EXPLICIT_KEY, '1')
        }
      } catch {
        // ignore storage errors
      }
      setLanguageState(valid)
    },
    [],
  )

  const value = useMemo<I18nContextValue>(() => {
    const activeBundle = LOCALE_BUNDLES[language] || en
    const currentLanguageMeta =
      SUPPORTED_LANGUAGE_OPTIONS.find((l) => l.code === language) || SUPPORTED_LANGUAGE_OPTIONS[0]

    const t = (path: string, fallback?: string): string => {
      const localVal = resolvePath(activeBundle, path)
      if (typeof localVal === 'string') return localVal
      const enVal = resolvePath(en, path)
      if (typeof enVal === 'string') return enVal
      return fallback ?? path
    }

    const tArray = <T = any>(path: string): T[] => {
      const localVal = resolvePath(activeBundle, path)
      if (Array.isArray(localVal)) return localVal as T[]
      const enVal = resolvePath(en, path)
      if (Array.isArray(enVal)) return enVal as T[]
      return []
    }

    return { language, setLanguage, t, tArray, currentLanguageMeta }
  }, [language, setLanguage])

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n() {
  const ctx = useContext(I18nContext)
  if (!ctx) throw new Error('useI18n must be used inside I18nProvider')
  return ctx
}
