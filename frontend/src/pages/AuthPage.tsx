import React, { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertCircle, CheckCircle2, Sprout } from 'lucide-react'
import { Button, Card, DistrictSelect, Input, Select } from '@/components/ui/primitives'
import { AnimatedGridPattern } from '@/components/ui/animated-grid-pattern'
import { GitHubStarButton } from '@/components/ui/GitHubStarButton'
import { ThemeToggleSwitch } from '@/components/ui/ThemeToggleSwitch'
import { LanguageSelector } from '@/components/layout/LanguageSelector'
import { api } from '@/lib/api'
import { EmailNotConfirmedError, useAuth } from '@/lib/auth'
import { SUPPORTED_LANGUAGE_OPTIONS, useI18n, type LanguageCode } from '@/lib/i18n'
import { useIndianLocations } from '@/lib/locations'
import { isSupabaseConfigured } from '@/lib/supabase'

type AuthMode = 'login' | 'register' | 'verify_otp' | 'forgot'

export function AuthPage() {
  const [searchParams] = useSearchParams()
  const initialMode = (searchParams.get('mode') === 'register' ? 'register' : 'login') as AuthMode
  const [mode, setMode] = useState<AuthMode>(initialMode)

  const {
    user,
    login,
    register,
    verifyEmailOtp,
    resendSignupOtp,
    requestPasswordReset,
    passwordRecovery,
    completeSupabasePasswordReset,
    verifyRecoveryOtpAndUpdatePassword,
    clearPasswordRecovery,
  } = useAuth()
  const { t, language, setLanguage } = useI18n()
  const states = useIndianLocations()
  const navigate = useNavigate()

  const stateNames = Object.keys(states)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [stateVal, setStateVal] = useState('Kerala')
  const [districtVal, setDistrictVal] = useState('Wayanad')
  const [prefLang, setPrefLang] = useState<LanguageCode>(language)

  useEffect(() => {
    setPrefLang(language)
  }, [language])

  const [resetToken, setResetToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [otpCode, setOtpCode] = useState('')
  const [resendingOtp, setResendingOtp] = useState(false)
  const [resetStage, setResetStage] = useState<'request' | 'confirm'>('request')

  const [error, setError] = useState<string | null>(null)
  const [infoMsg, setInfoMsg] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    const hashStr = window.location.hash.startsWith('#') ? window.location.hash.slice(1) : ''
    const hashParams = new URLSearchParams(hashStr)
    const errDesc = hashParams.get('error_description') || searchParams.get('error_description')
    const errCode = hashParams.get('error_code') || searchParams.get('error_code')
    if (errDesc || errCode) {
      const cleanMsg = errDesc ? errDesc.replace(/\+/g, ' ') : 'Verification link expired or invalid.'
      setError(`${cleanMsg} You can request a fresh verification code below or use Forgot Password.`)
      if (errCode === 'otp_expired') {
        setMode('verify_otp')
      }
      window.history.replaceState(null, '', window.location.pathname + window.location.search)
    }
  }, [searchParams])

  useEffect(() => {
    if (user && !passwordRecovery) {
      navigate(user.is_onboarded ? '/dashboard' : '/onboarding', { replace: true })
    }
  }, [user, passwordRecovery, navigate])

  useEffect(() => {
    if (passwordRecovery) {
      setError(null)
      setMode('forgot')
      setResetStage('confirm')
      setInfoMsg('Email recovery link verified. Enter a new password below to update your account.')
    }
  }, [passwordRecovery])

  const handleStateChange = (newState: string) => {
    setStateVal(newState)
    const dists = states[newState] || []
    setDistrictVal(dists[0] || '')
  }

  const validatePasswordClient = (pwd: string): string | null => {
    if (pwd.length < 8) return 'Password must be at least 8 characters.'
    if (!/[A-Z]/.test(pwd)) return 'Password must include an uppercase letter.'
    if (!/[a-z]/.test(pwd)) return 'Password must include a lowercase letter.'
    if (!/\d/.test(pwd)) return 'Password must include a number.'
    return null
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setInfoMsg(null)
    setSubmitting(true)

    try {
      if (mode === 'login') {
        const user = await login(email, password)
        navigate(user.is_onboarded ? '/dashboard' : '/onboarding')
      } else if (mode === 'register') {
        const pwdErr = validatePasswordClient(password)
        if (pwdErr) {
          setError(pwdErr)
          setSubmitting(false)
          return
        }
        const regRes = await register({
          name,
          email,
          password,
          state: stateVal,
          district: districtVal,
          preferred_language: prefLang,
        })
        if (regRes.requiresConfirmation) {
          setInfoMsg(
            regRes.message ||
              'Account created! Enter the 6-digit verification code sent to your inbox.',
          )
          if (regRes.email) {
            setEmail(regRes.email)
          }
          setPassword('')
          setOtpCode('')
          setMode('verify_otp')
        } else if (regRes.user) {
          navigate(regRes.user.is_onboarded ? '/dashboard' : '/onboarding')
        }
      } else if (mode === 'verify_otp') {
        const verifiedUser = await verifyEmailOtp(email, otpCode)
        navigate(verifiedUser.is_onboarded ? '/dashboard' : '/onboarding')
      } else if (mode === 'forgot') {
        if (resetStage === 'request') {
          const res = await requestPasswordReset(email)
          setInfoMsg(
            import.meta.env.DEV && res.devResetToken
              ? `${res.message} Development token: ${res.devResetToken}`
              : res.message,
          )
          if (!res.usesSupabaseLink && import.meta.env.DEV && res.devResetToken) {
            setResetToken(res.devResetToken)
          }
          setResetStage('confirm')
        } else {
          const pwdErr = validatePasswordClient(newPassword)
          if (pwdErr) {
            setError(pwdErr)
            setSubmitting(false)
            return
          }
          if (passwordRecovery) {
            await completeSupabasePasswordReset(newPassword)
            setInfoMsg('Password updated successfully. You can now sign in with your new password.')
          } else if (isSupabaseConfigured) {
            await verifyRecoveryOtpAndUpdatePassword(email, resetToken, newPassword)
            setInfoMsg('Password updated successfully. You can now sign in with your new password.')
          } else {
            const res = await api.post<{ message: string }>('/api/auth/reset-password', {
              token: resetToken,
              new_password: newPassword,
            })
            setInfoMsg(res.message)
          }
          setResetToken('')
          setNewPassword('')
          setMode('login')
          setResetStage('request')
        }
      }
    } catch (err: any) {
      if (err instanceof EmailNotConfirmedError) {
        setEmail(err.email)
        setOtpCode('')
        setError(null)
        setInfoMsg(err.message)
        setMode('verify_otp')
      } else {
        setError(err?.message || 'Authentication failed.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  const handleResendOtp = async () => {
    if (!email.trim()) {
      setError('Enter your email address first to resend the verification code.')
      return
    }
    setError(null)
    setInfoMsg(null)
    setResendingOtp(true)
    try {
      const msg = await resendSignupOtp(email)
      setInfoMsg(msg)
    } catch (err: any) {
      setError(err?.message || 'Could not resend verification code.')
    } finally {
      setResendingOtp(false)
    }
  }

  return (
    <div className="relative flex min-h-screen flex-col justify-between overflow-hidden bg-[#F8FAFC] px-4 py-6 dark:bg-[#0B1220]">
      <AnimatedGridPattern
        numSquares={40}
        maxOpacity={0.35}
        className="fill-green-400/40 stroke-green-400/35 [mask-image:radial-gradient(650px_circle_at_center,white,transparent)] dark:fill-lime-400/25 dark:stroke-lime-400/20"
      />
      <div className="relative z-10 mx-auto flex w-full max-w-5xl items-center justify-between">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#166534] text-white dark:bg-[#84CC16] dark:text-slate-950">
            <Sprout className="h-5 w-5" />
          </div>
          <span className="font-display text-lg font-extrabold">{t('common.brand')}</span>
        </Link>
        <div className="flex items-center gap-2.5">
          <LanguageSelector />
          <ThemeToggleSwitch />
          <GitHubStarButton />
        </div>
      </div>

      <div className="relative z-10 mx-auto my-8 w-full max-w-md">
        <Card className="p-6 sm:p-8">
          <h1 className="font-display text-2xl font-bold text-slate-900 dark:text-white">
            {mode === 'login'
              ? t('auth.loginTitle')
              : mode === 'register'
                ? t('auth.registerTitle')
                : mode === 'verify_otp'
                  ? 'Verify Your Email'
                  : t('auth.forgotTitle')}
          </h1>
          <p className="mt-1.5 text-sm text-slate-500 dark:text-slate-400">
            {mode === 'login'
              ? t('auth.loginSubtitle')
              : mode === 'register'
                ? t('auth.registerSubtitle')
                : mode === 'verify_otp'
                  ? 'Enter the 6-digit verification code sent to your inbox to activate your account.'
                  : t('auth.forgotSubtitle')}
          </p>

          {error && (
            <div
              role="alert"
              className="mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {infoMsg && (
            <div
              role="status"
              className="mt-4 flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="break-words">{infoMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            {mode === 'register' && (
              <div>
                <label
                  htmlFor="auth-name"
                  className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                >
                  {t('auth.name')}
                </label>
                <Input
                  id="auth-name"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ravi Nair"
                />
              </div>
            )}

            {(mode !== 'forgot' || resetStage === 'request') && (
              <div>
                <label
                  htmlFor="auth-email"
                  className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                >
                  {t('auth.email')}
                </label>
                <Input
                  id="auth-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="farmer@example.com"
                />
              </div>
            )}

            {mode !== 'forgot' && mode !== 'verify_otp' && (
              <div>
                <label
                  htmlFor="auth-password"
                  className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                >
                  {t('auth.password')}
                </label>
                <Input
                  id="auth-password"
                  type="password"
                  required
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                />
                {mode === 'register' && (
                  <p className="mt-1 text-[11px] text-slate-500">{t('auth.passwordHint')}</p>
                )}
              </div>
            )}

            {mode === 'register' && (
              <>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="auth-state"
                      className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                    >
                      {t('auth.state')}
                    </label>
                    <Select
                      id="auth-state"
                      value={stateVal}
                      onChange={(e) => handleStateChange(e.target.value)}
                    >
                      {stateNames.map((st) => (
                        <option key={st} value={st}>
                          {st}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <div>
                    <label
                      htmlFor="auth-district"
                      className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                    >
                      {t('auth.district')}
                    </label>
                    <DistrictSelect
                      id="auth-district"
                      state={stateVal}
                      statesMap={states}
                      value={districtVal}
                      onChange={setDistrictVal}
                      ariaLabel={t('auth.district')}
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="auth-language"
                    className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                  >
                    {t('auth.preferredLanguage')}
                  </label>
                  <Select
                    id="auth-language"
                    value={prefLang}
                    onChange={(e) => {
                      const next = e.target.value as LanguageCode
                      setPrefLang(next)
                      setLanguage(next, { explicit: true })
                    }}
                  >
                    {SUPPORTED_LANGUAGE_OPTIONS.map((opt) => (
                      <option key={opt.code} value={opt.code}>
                        {opt.nativeName} ({opt.name})
                      </option>
                    ))}
                  </Select>
                </div>
              </>
            )}

            {mode === 'forgot' && resetStage === 'confirm' && (
              <>
                {!passwordRecovery && (
                  <div>
                    <label
                      htmlFor="auth-reset-token"
                      className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                    >
                      {isSupabaseConfigured ? 'Recovery Code (6-digit OTP from email)' : t('auth.resetToken')}
                    </label>
                    <Input
                      id="auth-reset-token"
                      required
                      inputMode={isSupabaseConfigured ? 'numeric' : 'text'}
                      autoComplete="one-time-code"
                      value={resetToken}
                      onChange={(e) => setResetToken(e.target.value)}
                      placeholder={isSupabaseConfigured ? '123456' : undefined}
                    />
                  </div>
                )}
                <div>
                  <label
                    htmlFor="auth-new-password"
                    className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                  >
                    {t('auth.newPassword')}
                  </label>
                  <Input
                    id="auth-new-password"
                    type="password"
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                  />
                  <p className="mt-1 text-[11px] text-slate-500">{t('auth.passwordHint')}</p>
                </div>
              </>
            )}

            {mode === 'verify_otp' && (
              <div>
                <label
                  htmlFor="auth-otp-code"
                  className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-300"
                >
                  Verification Code (6-digit OTP)
                </label>
                <Input
                  id="auth-otp-code"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  required
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="123456"
                />
                <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                  <span>Check spam/promotions if not in inbox.</span>
                  <button
                    type="button"
                    disabled={resendingOtp}
                    onClick={handleResendOtp}
                    className="font-semibold text-[#166534] hover:underline disabled:opacity-50 dark:text-[#84CC16]"
                  >
                    {resendingOtp ? 'Sending...' : 'Resend code'}
                  </button>
                </div>
              </div>
            )}

            <Button type="submit" className="w-full" size="lg" disabled={submitting}>
              {submitting
                ? t('common.loading')
                : mode === 'login'
                  ? t('auth.loginBtn')
                  : mode === 'register'
                    ? t('auth.registerBtn')
                    : mode === 'verify_otp'
                      ? 'Verify Code & Continue'
                      : resetStage === 'request'
                        ? t('auth.sendResetBtn')
                        : t('auth.confirmResetBtn')}
            </Button>
          </form>

          <div className="mt-5 flex flex-col gap-2 text-center text-xs font-medium text-slate-600 dark:text-slate-400">
            {mode === 'login' && (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setError(null)
                    setMode('forgot')
                  }}
                  className="hover:text-[#166534] dark:hover:text-[#84CC16]"
                >
                  {t('auth.forgotLink')}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setError(null)
                    setInfoMsg(null)
                    setMode('verify_otp')
                  }}
                  className="hover:text-[#166534] dark:hover:text-[#84CC16]"
                >
                  Have a verification code? Verify email
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setError(null)
                    setMode('register')
                  }}
                  className="font-semibold text-[#166534] dark:text-[#84CC16]"
                >
                  {t('auth.needAccount')}
                </button>
              </>
            )}

            {mode === 'register' && (
              <button
                type="button"
                onClick={() => {
                  setError(null)
                  setMode('login')
                }}
                className="font-semibold text-[#166534] dark:text-[#84CC16]"
              >
                {t('auth.haveAccount')}
              </button>
            )}

            {mode === 'verify_otp' && (
              <button
                type="button"
                onClick={() => {
                  setError(null)
                  setInfoMsg(null)
                  setMode('login')
                }}
                className="font-semibold text-[#166534] dark:text-[#84CC16]"
              >
                {t('auth.backToLogin')}
              </button>
            )}

            {mode === 'forgot' && (
              <button
                type="button"
                onClick={() => {
                  setError(null)
                  clearPasswordRecovery()
                  setResetStage('request')
                  setMode('login')
                }}
                className="font-semibold text-[#166534] dark:text-[#84CC16]"
              >
                {t('auth.backToLogin')}
              </button>
            )}
          </div>
        </Card>
      </div>

      <div className="relative z-10 text-center text-xs text-slate-400">KrishiAI · Secure Farmer Session</div>
    </div>
  )
}
