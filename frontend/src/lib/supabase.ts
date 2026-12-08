import { createClient, type SupabaseClient } from '@supabase/supabase-js'

interface RuntimePublicConfig {
  supabaseUrl?: string
  supabasePublishableKey?: string
}

function readRuntimePublicConfig(): RuntimePublicConfig {
  if (typeof document === 'undefined') return {}
  try {
    const el = document.getElementById('krishiai-runtime-config')
    if (el?.textContent) {
      return JSON.parse(el.textContent) as RuntimePublicConfig
    }
  } catch {
    // ignore malformed runtime tag
  }
  return {}
}

const runtimeCfg = readRuntimePublicConfig()
const supabaseUrl = (import.meta.env.VITE_SUPABASE_URL || runtimeCfg.supabaseUrl || '').trim()
const supabasePublishableKey = (
  import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ||
  runtimeCfg.supabasePublishableKey ||
  ''
).trim()

export const isSupabaseConfigured = Boolean(supabaseUrl && supabasePublishableKey)

export const supabase: SupabaseClient | null = isSupabaseConfigured
  ? createClient(supabaseUrl, supabasePublishableKey, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
        storageKey: 'krishiai_supabase_auth',
      },
    })
  : null

export function normalizeAuthEmail(email: string): string {
  return email.trim().toLowerCase()
}
