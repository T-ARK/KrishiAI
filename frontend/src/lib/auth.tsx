import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'
import {
  getStoredLanguage,
  hasExplicitLanguageSelection,
  isValidLanguageCode,
  useI18n,
  type LanguageCode,
} from './i18n'
import { isSupabaseConfigured, normalizeAuthEmail, supabase } from './supabase'

export interface User {
  id: number
  name: string
  email: string
  state: string
  district: string
  preferred_language: LanguageCode
  is_onboarded: boolean
  created_at: string
}

interface AuthResponse {
  access_token: string
  token_type: string
  expires_at: string
  user: User
}

export interface RegisterResult {
  user: User | null
  requiresConfirmation: boolean
  email?: string
  message?: string
}

export class EmailNotConfirmedError extends Error {
  email: string
  constructor(message: string, email: string) {
    super(message)
    this.name = 'EmailNotConfirmedError'
    this.email = email
  }
}

export interface PasswordResetRequestResult {
  usesSupabaseLink: boolean
  message: string
  devResetToken?: string
}

interface AuthContextValue {
  user: User | null
  isLoading: boolean
  isAuthenticated: boolean
  login: (email: string, password: string) => Promise<User>
  loginWithGoogle: () => Promise<void>
  register: (payload: {
    name: string
    email: string
    password: string
    state: string
    district: string
    preferred_language: LanguageCode
  }) => Promise<RegisterResult>
  verifyEmailOtp: (email: string, otpCode: string) => Promise<User>
  resendSignupOtp: (email: string) => Promise<string>
  requestPasswordReset: (email: string) => Promise<PasswordResetRequestResult>
  logout: () => Promise<void>
  refreshUser: () => Promise<User | null>
  setUserLocal: (u: User) => void
  passwordRecovery: boolean
  completeSupabasePasswordReset: (newPassword: string) => Promise<void>
  verifyRecoveryOtpAndUpdatePassword: (email: string, otpCode: string, newPassword: string) => Promise<void>
  clearPasswordRecovery: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

function isEmailRateLimitError(message: string): boolean {
  return /rate\s*limit|429|over_email_send_rate_limit|error sending (confirmation|recovery) email/i.test(
    message,
  )
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [passwordRecovery, setPasswordRecovery] = useState<boolean>(false)
  const { setLanguage } = useI18n()

  const syncStickyLanguage = useCallback(
    async (me: User): Promise<User> => {
      if (hasExplicitLanguageSelection()) {
        const chosen = getStoredLanguage()
        if (chosen !== me.preferred_language) {
          try {
            return await api.put<User>('/api/auth/language', { preferred_language: chosen })
          } catch {
            return { ...me, preferred_language: chosen }
          }
        }
        return me
      }
      if (me.preferred_language && isValidLanguageCode(me.preferred_language)) {
        setLanguage(me.preferred_language, { explicit: false })
      }
      return me
    },
    [setLanguage],
  )

  const refreshUser = useCallback(async () => {
    const token = getToken()
    if (!token) {
      setUser(null)
      setIsLoading(false)
      return null
    }
    try {
      const me = await api.get<User>('/api/auth/me')
      const synced = await syncStickyLanguage(me)
      setUser(synced)
      return synced
    } catch {
      setToken(null)
      setUser(null)
      return null
    } finally {
      setIsLoading(false)
    }
  }, [syncStickyLanguage])

  useEffect(() => {
    let active = true

    const init = async () => {
      if (isSupabaseConfigured && supabase) {
        const {
          data: { session },
        } = await supabase.auth.getSession()
        if (!active) return
        if (session?.access_token) {
          setToken(session.access_token)
        }
      }
      await refreshUser()
    }

    init()

    const handleUnauth = () => {
      setUser(null)
      if (isSupabaseConfigured && supabase) {
        void supabase.auth.signOut().catch(() => {})
      }
    }
    window.addEventListener('krishiai:unauthorized', handleUnauth)

    const subscription =
      isSupabaseConfigured && supabase
        ? supabase.auth.onAuthStateChange((event, session) => {
            if (event === 'PASSWORD_RECOVERY') {
              setPasswordRecovery(true)
            } else if (event === 'SIGNED_OUT') {
              setPasswordRecovery(false)
              setToken(null)
              setUser(null)
            } else if (session?.access_token) {
              setToken(session.access_token)
              if (event === 'SIGNED_IN') {
                void refreshUser()
              }
            }
          }).data.subscription
        : null

    return () => {
      active = false
      window.removeEventListener('krishiai:unauthorized', handleUnauth)
      subscription?.unsubscribe()
    }
  }, [refreshUser])

  const login = async (email: string, password: string) => {
    const cleanEmail = normalizeAuthEmail(email)

    if (isSupabaseConfigured && supabase) {
      const { data, error } = await supabase.auth.signInWithPassword({
        email: cleanEmail,
        password,
      })
      if (!error && data.session?.access_token) {
        setToken(data.session.access_token)
        const me = await api.get<User>('/api/auth/me')
        const synced = await syncStickyLanguage(me)
        setUser(synced)
        return synced
      }
      if (
        error &&
        ((error as { code?: string }).code === 'email_not_confirmed' ||
          /email not confirmed/i.test(error.message))
      ) {
        throw new EmailNotConfirmedError(
          'Your email is not verified yet. Enter the verification code from your inbox below.',
          cleanEmail,
        )
      }

      // Fall back to direct backend authentication for accounts created during email rate limits
      // or when Supabase Auth endpoints are rate-limited.
      try {
        const res = await api.post<AuthResponse>('/api/auth/login', {
          email: cleanEmail,
          password,
        })
        setToken(res.access_token)
        const synced = await syncStickyLanguage(res.user)
        setUser(synced)
        return synced
      } catch (backendErr) {
        throw backendErr instanceof Error ? backendErr : new Error(error?.message || 'Sign in failed.')
      }
    }

    const res = await api.post<AuthResponse>('/api/auth/login', { email: cleanEmail, password })
    setToken(res.access_token)
    const synced = await syncStickyLanguage(res.user)
    setUser(synced)
    return synced
  }

  const register = async (payload: {
    name: string
    email: string
    password: string
    state: string
    district: string
    preferred_language: LanguageCode
  }): Promise<RegisterResult> => {
    const cleanEmail = normalizeAuthEmail(payload.email)
    const chosenLanguage = hasExplicitLanguageSelection()
      ? getStoredLanguage()
      : payload.preferred_language

    if (isSupabaseConfigured && supabase) {
      const { data, error } = await supabase.auth.signUp({
        email: cleanEmail,
        password: payload.password,
        options: {
          emailRedirectTo: `${window.location.origin}/auth`,
          data: {
            name: payload.name.trim(),
            state: payload.state.trim(),
            district: payload.district.trim(),
            preferred_language: chosenLanguage,
          },
        },
      })
      if (error) {
        if (isEmailRateLimitError(error.message)) {
          throw new Error(
            'Supabase email rate limit reached (2 emails/hour on built-in mail). Please wait a few minutes or configure Custom SMTP in Supabase.',
          )
        }
        throw new Error(error.message)
      }
      // Supabase returns empty identities array (no error, no session, no email) if the email already exists
      if (data.user && Array.isArray(data.user.identities) && data.user.identities.length === 0) {
        throw new Error(
          'An account with this email already exists. Please sign in or use Forgot Password to reset your password.',
        )
      }
      if (!data.session?.access_token) {
        return {
          user: null,
          requiresConfirmation: true,
          email: cleanEmail,
          message:
            'Account created! Enter the 6-digit verification code sent to your email (or click the verification link if your inbox received one).',
        }
      }
      setToken(data.session.access_token)
      const me = await api.get<User>('/api/auth/me')
      const synced = await syncStickyLanguage(me)
      setUser(synced)
      return { user: synced, requiresConfirmation: false }
    }

    const res = await api.post<AuthResponse>('/api/auth/register', {
      ...payload,
      email: cleanEmail,
      preferred_language: chosenLanguage,
    })
    setToken(res.access_token)
    setUser(res.user)
    setLanguage(chosenLanguage, { explicit: true })
    return { user: res.user, requiresConfirmation: false }
  }

  const verifyEmailOtp = async (email: string, otpCode: string): Promise<User> => {
    if (!isSupabaseConfigured || !supabase) {
      throw new Error('Supabase authentication is not configured.')
    }
    const cleanEmail = normalizeAuthEmail(email)
    const cleanOtp = otpCode.replace(/\s+/g, '')
    const { data, error } = await supabase.auth.verifyOtp({
      email: cleanEmail,
      token: cleanOtp,
      type: 'email',
    })
    if (error || !data.session?.access_token) {
      const msg = error?.message || 'Invalid or expired verification code.'
      if (/expired|invalid/i.test(msg)) {
        throw new Error(
          'Verification code is invalid or expired. If you already clicked a verification link in your email, sign in with your password; otherwise click Resend code.',
        )
      }
      throw new Error(msg)
    }
    setToken(data.session.access_token)
    const me = await api.get<User>('/api/auth/me')
    const synced = await syncStickyLanguage(me)
    setUser(synced)
    return synced
  }

  const resendSignupOtp = async (email: string): Promise<string> => {
    if (!isSupabaseConfigured || !supabase) {
      throw new Error('Supabase authentication is not configured.')
    }
    const cleanEmail = normalizeAuthEmail(email)
    const { error } = await supabase.auth.resend({
      type: 'signup',
      email: cleanEmail,
      options: {
        emailRedirectTo: `${window.location.origin}/auth`,
      },
    })
    if (error) {
      if (isEmailRateLimitError(error.message)) {
        throw new Error(
          'Email rate limit reached on Supabase built-in mail. Wait a few minutes or configure Custom SMTP in Supabase.',
        )
      }
      throw new Error(error.message)
    }
    return `A new verification code has been sent to ${cleanEmail}.`
  }

  const requestPasswordReset = async (email: string): Promise<PasswordResetRequestResult> => {
    const cleanEmail = normalizeAuthEmail(email)
    if (isSupabaseConfigured && supabase) {
      const { error } = await supabase.auth.resetPasswordForEmail(cleanEmail, {
        redirectTo: `${window.location.origin}/auth`,
      })
      if (!error) {
        return {
          usesSupabaseLink: true,
          message:
            'Password recovery email sent! Click the reset link in your inbox OR enter the 6-digit recovery code below.',
        }
      }
      if (isEmailRateLimitError(error.message)) {
        throw new Error(
          'Supabase email rate limit reached (2 emails/hour on built-in mail). Please wait a few minutes or configure Custom SMTP in Supabase.',
        )
      }
      throw new Error(error.message)
    }

    const res = await api.post<{ message: string; dev_reset_token?: string }>(
      '/api/auth/forgot-password',
      { email: cleanEmail },
    )
    return {
      usesSupabaseLink: false,
      message: res.message,
      devResetToken: import.meta.env.DEV ? res.dev_reset_token : undefined,
    }
  }

  const completeSupabasePasswordReset = async (newPassword: string) => {
    if (!isSupabaseConfigured || !supabase) {
      throw new Error('Supabase authentication is not configured.')
    }
    const { error } = await supabase.auth.updateUser({ password: newPassword })
    if (error) {
      throw new Error(error.message)
    }
    setPasswordRecovery(false)
    await supabase.auth.signOut().catch(() => {})
    setToken(null)
    setUser(null)
  }

  const verifyRecoveryOtpAndUpdatePassword = async (
    email: string,
    otpCode: string,
    newPassword: string,
  ) => {
    if (!isSupabaseConfigured || !supabase) {
      throw new Error('Supabase authentication is not configured.')
    }
    const cleanEmail = normalizeAuthEmail(email)
    const cleanOtp = otpCode.replace(/\s+/g, '')
    const { data, error } = await supabase.auth.verifyOtp({
      email: cleanEmail,
      token: cleanOtp,
      type: 'recovery',
    })
    if (error || !data.session?.access_token) {
      throw new Error(error?.message || 'Invalid or expired recovery code.')
    }
    const { error: updateErr } = await supabase.auth.updateUser({ password: newPassword })
    if (updateErr) {
      throw new Error(updateErr.message)
    }
    setPasswordRecovery(false)
    await supabase.auth.signOut().catch(() => {})
    setToken(null)
    setUser(null)
  }

  const clearPasswordRecovery = () => setPasswordRecovery(false)

  const loginWithGoogle = async () => {
    if (!isSupabaseConfigured || !supabase) {
      throw new Error('Google sign-in requires Supabase authentication to be configured.')
    }
    const { error } = await supabase.auth.signInWithOAuth({
      provider: 'google',
      options: {
        redirectTo: `${window.location.origin}/auth`,
      },
    })
    if (error) {
      throw new Error(error.message)
    }
  }

  const logout = async () => {
    try {
      await api.post('/api/auth/logout')
    } catch {
      // ignore if token already expired
    } finally {
      if (isSupabaseConfigured && supabase) {
        await supabase.auth.signOut().catch(() => {})
      }
      setToken(null)
      setUser(null)
    }
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: Boolean(user),
        login,
        loginWithGoogle,
        register,
        verifyEmailOtp,
        resendSignupOtp,
        requestPasswordReset,
        logout,
        refreshUser,
        setUserLocal: setUser,
        passwordRecovery,
        completeSupabasePasswordReset,
        verifyRecoveryOtpAndUpdatePassword,
        clearPasswordRecovery,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
