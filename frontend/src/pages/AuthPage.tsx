/*
From Uiverse.io by JohnnyCSilva - https://uiverse.io/JohnnyCSilva/bad-cheetah-74
MIT License, Copyright (c) JohnnyCSilva (João Silva)
*/
import React, { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertCircle, CheckCircle2, Sprout } from 'lucide-react'
import { DistrictSelect, Select } from '@/components/ui/primitives'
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

const REMEMBER_EMAIL_KEY = 'krishiai_remembered_email'

function readRememberedEmail(): string {
  try {
    return localStorage.getItem(REMEMBER_EMAIL_KEY) || ''
  } catch {
    return ''
  }
}

function EmailAtIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="20" viewBox="0 0 32 32" height="20" fill="currentColor" aria-hidden="true" className="shrink-0 text-slate-600 dark:text-slate-300">
      <g data-name="Layer 3">
        <path d="m30.853 13.87a15 15 0 0 0 -29.729 4.082 15.1 15.1 0 0 0 12.876 12.918 15.6 15.6 0 0 0 2.016.13 14.85 14.85 0 0 0 7.715-2.145 1 1 0 1 0 -1.031-1.711 13.007 13.007 0 1 1 5.458-6.529 2.149 2.149 0 0 1 -4.158-.759v-10.856a1 1 0 0 0 -2 0v1.726a8 8 0 1 0 .2 10.325 4.135 4.135 0 0 0 7.83.274 15.2 15.2 0 0 0 .823-7.455zm-14.853 8.13a6 6 0 1 1 6-6 6.006 6.006 0 0 1 -6 6z" />
      </g>
    </svg>
  )
}

function PasswordLockIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width="20" viewBox="-64 0 512 512" height="20" fill="currentColor" aria-hidden="true" className="shrink-0 text-slate-600 dark:text-slate-300">
      <path d="m336 512h-288c-26.453125 0-48-21.523438-48-48v-224c0-26.476562 21.546875-48 48-48h288c26.453125 0 48 21.523438 48 48v224c0 26.476562-21.546875 48-48 48zm-288-288c-8.8125 0-16 7.167969-16 16v224c0 8.832031 7.1875 16 16 16h288c8.8125 0 16-7.167969 16-16v-224c0-8.832031-7.1875-16-16-16zm0 0" />
      <path d="m304 224c-8.832031 0-16-7.167969-16-16v-80c0-52.929688-43.070312-96-96-96s-96 43.070312-96 96v80c0 8.832031-7.167969 16-16 16s-16-7.167969-16-16v-80c0-70.59375 57.40625-128 128-128s128 57.40625 128 128v80c0 8.832031-7.167969 16-16 16zm0 0" />
    </svg>
  )
}

function GoogleLogoIcon() {
  return (
    <svg xmlSpace="preserve" viewBox="0 0 512 512" width="20" height="20" aria-hidden="true">
      <path
        d="M113.47,309.408L95.648,375.94l-65.139,1.378C11.042,341.211,0,299.9,0,256 c0-42.451,10.324-82.483,28.624-117.732h0.014l57.992,10.632l25.404,57.644c-5.317,15.501-8.215,32.141-8.215,49.456 C103.821,274.792,107.225,292.797,113.47,309.408z"
        style={{ fill: '#FBBB00' }}
      />
      <path
        d="M507.527,208.176C510.467,223.662,512,239.655,512,256c0,18.328-1.927,36.206-5.598,53.451 c-12.462,58.683-45.025,109.925-90.134,146.187l-0.014-0.014l-73.044-3.727l-10.338-64.535 c29.932-17.554,53.324-45.025,65.646-77.911h-136.89V208.176h138.887L507.527,208.176L507.527,208.176z"
        style={{ fill: '#518EF8' }}
      />
      <path
        d="M416.253,455.624l0.014,0.014C372.396,490.901,316.666,512,256,512 c-97.491,0-182.252-54.491-225.491-134.681l82.961-67.91c21.619,57.698,77.278,98.771,142.53,98.771 c28.047,0,54.323-7.582,76.87-20.818L416.253,455.624z"
        style={{ fill: '#28B446' }}
      />
      <path
        d="M419.404,58.936l-82.933,67.896c-23.335-14.586-50.919-23.012-80.471-23.012 c-66.729,0-123.429,42.957-143.965,102.724l-83.397-68.276h-0.014C71.23,56.123,157.06,0,256,0 C318.115,0,375.068,22.126,419.404,58.936z"
        style={{ fill: '#F14336' }}
      />
    </svg>
  )
}

export function AuthPage() {
  const [searchParams] = useSearchParams()
  const initialMode = (searchParams.get('mode') === 'register' ? 'register' : 'login') as AuthMode
  const [mode, setMode] = useState<AuthMode>(initialMode)

  const {
    user,
    login,
    loginWithGoogle,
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

  const rememberedEmail = readRememberedEmail()
  const stateNames = Object.keys(states)
  const [name, setName] = useState('')
  const [email, setEmail] = useState(rememberedEmail)
  const [password, setPassword] = useState('')
  const [rememberMe, setRememberMe] = useState(Boolean(rememberedEmail))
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
  const [googleLoading, setGoogleLoading] = useState(false)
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
      const cleanMsg = errDesc ? errDesc.replace(/\+/g, ' ') : 'Authentication could not be completed.'
      setError(`${cleanMsg} You can request a fresh verification code or try again.`)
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

  const persistRememberedEmail = (rawEmail: string) => {
    try {
      const normalized = rawEmail.trim().toLowerCase()
      if (rememberMe && normalized) {
        localStorage.setItem(REMEMBER_EMAIL_KEY, normalized)
      } else {
        localStorage.removeItem(REMEMBER_EMAIL_KEY)
      }
    } catch {
      // ignore storage restrictions
    }
  }

  const handleGoogleSignIn = async () => {
    setError(null)
    setInfoMsg(null)
    setGoogleLoading(true)
    try {
      await loginWithGoogle()
    } catch (err: any) {
      setError(err?.message || 'Could not start Google sign-in.')
      setGoogleLoading(false)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setInfoMsg(null)
    setSubmitting(true)

    try {
      if (mode === 'login') {
        persistRememberedEmail(email)
        const loggedUser = await login(email, password)
        navigate(loggedUser.is_onboarded ? '/dashboard' : '/onboarding')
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

      <div className="relative z-10 mx-auto my-8 flex w-full justify-center">
        <form onSubmit={handleSubmit} className="uiverse-auth-form">
          {mode !== 'login' && (
            <div className="mb-1">
              <h1 className="font-display text-xl font-bold text-[#151717] dark:text-white">
                {mode === 'register'
                  ? t('auth.registerTitle')
                  : mode === 'verify_otp'
                    ? 'Verify Your Email'
                    : t('auth.forgotTitle')}
              </h1>
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                {mode === 'register'
                  ? t('auth.registerSubtitle')
                  : mode === 'verify_otp'
                    ? 'Enter the 6-digit verification code sent to your inbox to activate your account.'
                    : t('auth.forgotSubtitle')}
              </p>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          {infoMsg && (
            <div
              role="status"
              className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span className="break-words">{infoMsg}</span>
            </div>
          )}

          {mode === 'register' && (
            <>
              <div className="uiverse-auth-label-wrap">
                <label htmlFor="auth-name" className="uiverse-auth-label">
                  {t('auth.name')}
                </label>
              </div>
              <div className="uiverse-auth-input-box">
                <input
                  id="auth-name"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ravi Nair"
                  className="uiverse-auth-input !ml-1"
                />
              </div>
            </>
          )}

          {(mode !== 'forgot' || resetStage === 'request') && (
            <>
              <div className="uiverse-auth-label-wrap">
                <label htmlFor="auth-email" className="uiverse-auth-label">
                  {mode === 'login' ? 'Email' : t('auth.email')}
                </label>
              </div>
              <div className="uiverse-auth-input-box">
                <EmailAtIcon />
                <input
                  id="auth-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Enter your Email"
                  className="uiverse-auth-input"
                />
              </div>
            </>
          )}

          {mode !== 'forgot' && mode !== 'verify_otp' && (
            <>
              <div className="uiverse-auth-label-wrap">
                <label htmlFor="auth-password" className="uiverse-auth-label">
                  {mode === 'login' ? 'Password' : t('auth.password')}
                </label>
              </div>
              <div className="uiverse-auth-input-box">
                <PasswordLockIcon />
                <input
                  id="auth-password"
                  type="password"
                  required
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your Password"
                  className="uiverse-auth-input"
                />
              </div>
              {mode === 'register' && (
                <p className="text-[11px] text-slate-500 dark:text-slate-400">{t('auth.passwordHint')}</p>
              )}
            </>
          )}

          {mode === 'login' && (
            <div className="uiverse-auth-row mt-1">
              <label className="uiverse-auth-remember">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="h-3.5 w-3.5 rounded-full accent-[#2d79f3]"
                />
                <span>Remember me</span>
              </label>
              <button
                type="button"
                onClick={() => {
                  setError(null)
                  setInfoMsg(null)
                  setMode('forgot')
                }}
                className="uiverse-auth-span"
              >
                Forgot password?
              </button>
            </div>
          )}

          {mode === 'register' && (
            <>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="auth-state" className="uiverse-auth-label mb-1 block">
                    {t('auth.state')}
                  </label>
                  <Select
                    id="auth-state"
                    value={stateVal}
                    onChange={(e) => handleStateChange(e.target.value)}
                    className="!h-[50px] !rounded-[10px] !border-[1.5px] !border-[#ecedec] !bg-white !shadow-none focus:!border-[#2d79f3] dark:!border-slate-700 dark:!bg-[#0f172a]"
                  >
                    {stateNames.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </Select>
                </div>
                <div>
                  <label htmlFor="auth-district" className="uiverse-auth-label mb-1 block">
                    {t('auth.district')}
                  </label>
                  <DistrictSelect
                    id="auth-district"
                    state={stateVal}
                    statesMap={states}
                    value={districtVal}
                    onChange={setDistrictVal}
                    ariaLabel={t('auth.district')}
                    className="!h-[50px] !rounded-[10px] !border-[1.5px] !border-[#ecedec] !bg-white !shadow-none focus:!border-[#2d79f3] dark:!border-slate-700 dark:!bg-[#0f172a]"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="auth-language" className="uiverse-auth-label mb-1 block">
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
                  className="!h-[50px] !rounded-[10px] !border-[1.5px] !border-[#ecedec] !bg-white !shadow-none focus:!border-[#2d79f3] dark:!border-slate-700 dark:!bg-[#0f172a]"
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
                <>
                  <div className="uiverse-auth-label-wrap">
                    <label htmlFor="auth-reset-token" className="uiverse-auth-label">
                      {isSupabaseConfigured ? 'Recovery Code (6-digit OTP from email)' : t('auth.resetToken')}
                    </label>
                  </div>
                  <div className="uiverse-auth-input-box">
                    <input
                      id="auth-reset-token"
                      required
                      inputMode={isSupabaseConfigured ? 'numeric' : 'text'}
                      autoComplete="one-time-code"
                      value={resetToken}
                      onChange={(e) => setResetToken(e.target.value)}
                      placeholder={isSupabaseConfigured ? '123456' : 'Enter reset token'}
                      className="uiverse-auth-input !ml-1"
                    />
                  </div>
                </>
              )}
              <div className="uiverse-auth-label-wrap">
                <label htmlFor="auth-new-password" className="uiverse-auth-label">
                  {t('auth.newPassword')}
                </label>
              </div>
              <div className="uiverse-auth-input-box">
                <PasswordLockIcon />
                <input
                  id="auth-new-password"
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Enter new password"
                  className="uiverse-auth-input"
                />
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">{t('auth.passwordHint')}</p>
            </>
          )}

          {mode === 'verify_otp' && (
            <>
              <div className="uiverse-auth-label-wrap">
                <label htmlFor="auth-otp-code" className="uiverse-auth-label">
                  Verification Code (6-digit OTP)
                </label>
              </div>
              <div className="uiverse-auth-input-box">
                <input
                  id="auth-otp-code"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  required
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="123456"
                  className="uiverse-auth-input !ml-1 tracking-widest"
                />
              </div>
              <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
                <span>Check spam/promotions if not in inbox.</span>
                <button
                  type="button"
                  disabled={resendingOtp}
                  onClick={handleResendOtp}
                  className="uiverse-auth-span !ml-0 !text-[12px]"
                >
                  {resendingOtp ? 'Sending...' : 'Resend code'}
                </button>
              </div>
            </>
          )}

          <button type="submit" className="uiverse-auth-submit" disabled={submitting || googleLoading}>
            {submitting
              ? t('common.loading')
              : mode === 'login'
                ? 'Sign In'
                : mode === 'register'
                  ? t('auth.registerBtn')
                  : mode === 'verify_otp'
                    ? 'Verify Code & Continue'
                    : resetStage === 'request'
                      ? t('auth.sendResetBtn')
                      : t('auth.confirmResetBtn')}
          </button>

          {mode === 'login' && (
            <>
              <p className="uiverse-auth-text">
                Don&apos;t have an account?
                <button
                  type="button"
                  onClick={() => {
                    setError(null)
                    setInfoMsg(null)
                    setMode('register')
                  }}
                  className="uiverse-auth-span"
                >
                  Sign Up
                </button>
              </p>

              {isSupabaseConfigured && (
                <>
                  <p className="uiverse-auth-text uiverse-auth-line">Or With</p>
                  <button
                    type="button"
                    disabled={submitting || googleLoading}
                    onClick={handleGoogleSignIn}
                    className="uiverse-auth-social-btn"
                  >
                    <GoogleLogoIcon />
                    <span>{googleLoading ? 'Connecting to Google...' : 'Google'}</span>
                  </button>
                  <p className="uiverse-auth-text mt-2">
                    <button
                      type="button"
                      onClick={() => {
                        setError(null)
                        setInfoMsg(null)
                        setMode('verify_otp')
                      }}
                      className="uiverse-auth-span !ml-0 text-xs"
                    >
                      Have a verification code? Verify email
                    </button>
                  </p>
                </>
              )}
            </>
          )}

          {mode === 'register' && (
            <>
              <p className="uiverse-auth-text">
                Already have an account?
                <button
                  type="button"
                  onClick={() => {
                    setError(null)
                    setInfoMsg(null)
                    setMode('login')
                  }}
                  className="uiverse-auth-span"
                >
                  Sign In
                </button>
              </p>

              {isSupabaseConfigured && (
                <>
                  <p className="uiverse-auth-text uiverse-auth-line">Or With</p>
                  <button
                    type="button"
                    disabled={submitting || googleLoading}
                    onClick={handleGoogleSignIn}
                    className="uiverse-auth-social-btn"
                  >
                    <GoogleLogoIcon />
                    <span>{googleLoading ? 'Connecting to Google...' : 'Google'}</span>
                  </button>
                </>
              )}
            </>
          )}

          {mode === 'verify_otp' && (
            <p className="uiverse-auth-text">
              <button
                type="button"
                onClick={() => {
                  setError(null)
                  setInfoMsg(null)
                  setMode('login')
                }}
                className="uiverse-auth-span !ml-0"
              >
                {t('auth.backToLogin')}
              </button>
            </p>
          )}

          {mode === 'forgot' && (
            <p className="uiverse-auth-text">
              <button
                type="button"
                onClick={() => {
                  setError(null)
                  setInfoMsg(null)
                  clearPasswordRecovery()
                  setResetStage('request')
                  setMode('login')
                }}
                className="uiverse-auth-span !ml-0"
              >
                {t('auth.backToLogin')}
              </button>
            </p>
          )}
        </form>
      </div>

      <div className="relative z-10 text-center text-xs text-slate-400">KrishiAI · Secure Farmer Session</div>
    </div>
  )
}
