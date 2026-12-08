import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  CloudSun,
  FlaskConical,
  Globe,
  Leaf,
  ShieldCheck,
  Sparkles,
  Sprout,
  Store,
} from 'lucide-react'
import { LanguageSelector } from '@/components/layout/LanguageSelector'
import { Button } from '@/components/ui/primitives'
import { AnimatedGridPattern } from '@/components/ui/animated-grid-pattern'
import { GitHubStarButton } from '@/components/ui/GitHubStarButton'
import { MobileMenuToggle } from '@/components/ui/MobileMenuToggle'
import { ThemeToggleSwitch } from '@/components/ui/ThemeToggleSwitch'
import { ScrollVelocityContainer, ScrollVelocityRow } from '@/components/ui/scroll-based-velocity'
import { useAuth } from '@/lib/auth'
import { SUPPORTED_LANGUAGE_OPTIONS, useI18n } from '@/lib/i18n'

const STOCK_GALLERY = [
  { src: '/images/hero-paddy-india.jpg', alt: 'Paddy fields in Uttar Pradesh, India (CC0 Public Domain)' },
  { src: '/images/farmer-paddy-work.jpg', alt: 'Rice paddy cultivation field (CC0 Public Domain)' },
  { src: '/images/wheat-field.jpg', alt: 'Golden cereal harvest field (CC0 Public Domain)' },
  { src: '/images/green-leaves.jpg', alt: 'Healthy green crop foliage with moisture droplets (CC0 Public Domain)' },
  { src: '/images/paddy-evening.jpg', alt: 'Evening light over green rice paddy fields (CC0 Public Domain)' },
]

export function LandingPage() {
  const { t, tArray, language, setLanguage } = useI18n()
  const { isAuthenticated } = useAuth()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const features = [
    {
      icon: Bot,
      title: t('landing.features.assistantTitle'),
      desc: t('landing.features.assistantDesc'),
      span: 'lg:col-span-6',
      tag: 'RAG · Voice · 10 Languages',
    },
    {
      icon: Leaf,
      title: t('landing.features.doctorTitle'),
      desc: t('landing.features.doctorDesc'),
      span: 'lg:col-span-6',
      tag: 'OpenCV · Vision Screening',
    },
    {
      icon: CloudSun,
      title: t('landing.features.weatherTitle'),
      desc: t('landing.features.weatherDesc'),
      span: 'lg:col-span-4',
      tag: 'Live Open-Meteo API',
    },
    {
      icon: Sprout,
      title: t('landing.features.cropsTitle'),
      desc: t('landing.features.cropsDesc'),
      span: 'lg:col-span-4',
      tag: 'Deterministic Engine',
    },
    {
      icon: FlaskConical,
      title: t('landing.features.soilTitle'),
      desc: t('landing.features.soilDesc'),
      span: 'lg:col-span-4',
      tag: 'Soil Health Card Rules',
    },
    {
      icon: Store,
      title: t('landing.features.marketTitle'),
      desc: t('landing.features.marketDesc'),
      span: 'lg:col-span-12',
      tag: 'AGMARKNET Provenance',
    },
  ]

  const steps = tArray<{ title: string; desc: string }>('landing.steps')
  const benefits = tArray<string>('landing.benefits')
  const stats = tArray<{ value: string; label: string }>('landing.stats')

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#0F172A] dark:bg-[#0B1220] dark:text-slate-100">
      {/* 1. Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-300 bg-white/85 backdrop-blur-md dark:border-slate-800 dark:bg-[#111827]/85">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <MobileMenuToggle checked={mobileMenuOpen} onChange={setMobileMenuOpen} />
            <Link to="/" className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#166534] text-white shadow-sm dark:bg-[#84CC16] dark:text-slate-950">
                <Sprout className="h-5 w-5" />
              </div>
              <span className="font-display text-lg font-extrabold tracking-tight">{t('common.brand')}</span>
            </Link>
          </div>

          <nav className="hidden items-center gap-6 text-sm font-medium text-slate-600 dark:text-slate-300 lg:flex">
            <a href="#features" className="hover:text-[#166534] dark:hover:text-[#84CC16]">
              {t('nav.features')}
            </a>
            <a href="#how-it-works" className="hover:text-[#166534] dark:hover:text-[#84CC16]">
              {t('nav.howItWorks')}
            </a>
            <a href="#languages" className="hover:text-[#166534] dark:hover:text-[#84CC16]">
              {t('nav.languages')}
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <LanguageSelector className="hidden sm:inline-flex" />
            <div className="hidden sm:inline-flex">
              <ThemeToggleSwitch />
            </div>
            <Link to={isAuthenticated ? '/dashboard' : '/auth'}>
              <Button size="sm">{isAuthenticated ? t('nav.dashboard') : t('nav.signIn')}</Button>
            </Link>
            {/* GitHub Star button positioned at rightmost side of header */}
            <GitHubStarButton />
          </div>
        </div>

        {/* Mobile Dropdown Menu */}
        {mobileMenuOpen && (
          <div className="border-t border-slate-300 bg-white px-4 py-4 dark:border-slate-800 dark:bg-[#111827] lg:hidden">
            <div className="flex flex-col gap-3 text-sm font-semibold">
              <a href="#features" onClick={() => setMobileMenuOpen(false)}>
                {t('nav.features')}
              </a>
              <a href="#how-it-works" onClick={() => setMobileMenuOpen(false)}>
                {t('nav.howItWorks')}
              </a>
              <a href="#languages" onClick={() => setMobileMenuOpen(false)}>
                {t('nav.languages')}
              </a>
              <div className="flex items-center justify-between pt-2">
                <LanguageSelector />
                <ThemeToggleSwitch />
              </div>
            </div>
          </div>
        )}
      </header>

      {/* 2. Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-300 bg-white dark:border-slate-800 dark:bg-[#111827]">
        <AnimatedGridPattern
          numSquares={45}
          maxOpacity={0.38}
          duration={3.5}
          repeatDelay={0.6}
          className="fill-green-400/40 stroke-green-400/35 [mask-image:radial-gradient(700px_circle_at_center,white,transparent)] dark:fill-lime-400/25 dark:stroke-lime-400/20"
        />
        <div className="relative z-10 mx-auto grid max-w-7xl grid-cols-1 items-center gap-10 px-4 py-14 sm:px-6 lg:grid-cols-12 lg:px-8 lg:py-20">
          <div className="space-y-6 lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50/80 px-3.5 py-1.5 text-xs font-semibold text-[#166534] dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-lime-400">
              <Sparkles className="h-3.5 w-3.5" />
              <span>{t('landing.badge')}</span>
            </div>

            <h1 className="font-display text-4xl font-extrabold leading-[1.1] tracking-tight text-slate-900 dark:text-white sm:text-5xl lg:text-[3.35rem]">
              {t('landing.heroTitle')}
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-slate-600 dark:text-slate-300 sm:text-lg">
              {t('landing.heroSubtitle')}
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <Link to={isAuthenticated ? '/dashboard' : '/auth?mode=register'}>
                <Button size="lg" className="gap-2">
                  <span>{t('landing.startFarming')}</span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <a href="#features">
                <Button size="lg" variant="outline">
                  {t('landing.exploreFeatures')}
                </Button>
              </a>
            </div>
          </div>

          {/* Bento Hero Preview Visual with Free CC0 Stock Agricultural Photography */}
          <div className="lg:col-span-6">
            <div className="bento-card overflow-hidden bg-gradient-to-br from-slate-50 to-emerald-50/40 p-4 dark:from-slate-900 dark:to-emerald-950/20 sm:p-5">
              <div className="grid grid-cols-12 gap-3.5">
                <div className="relative col-span-12 overflow-hidden rounded-2xl border border-slate-300 dark:border-slate-700">
                  <img
                    src="/images/hero-paddy-india.jpg"
                    alt="Lush Indian paddy fields at dusk"
                    className="h-56 w-full object-cover transition-transform duration-700 hover:scale-105 sm:h-64"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-slate-950/75 via-slate-900/15 to-transparent" />
                  <div className="absolute bottom-3 left-3 right-3 flex items-end justify-between gap-2 text-white">
                    <div>
                      <span className="inline-flex items-center gap-1 rounded-full bg-[#84CC16] px-2.5 py-0.5 text-[11px] font-bold text-slate-950">
                        Kharif · Live Agronomy
                      </span>
                      <p className="mt-1 text-sm font-bold">District Weather, Soil &amp; Disease Intelligence</p>
                    </div>
                  </div>
                </div>

                <div className="col-span-6 overflow-hidden rounded-xl border border-slate-300 bg-white dark:border-slate-700 dark:bg-slate-900">
                  <img
                    src="/images/green-leaves.jpg"
                    alt="Healthy green crop foliage"
                    className="h-24 w-full object-cover"
                  />
                  <div className="p-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-900 dark:text-white">AI Plant Doctor</span>
                      <Leaf className="h-4 w-4 text-[#166534] dark:text-[#84CC16]" />
                    </div>
                    <p className="mt-0.5 text-[11px] text-slate-500">OpenCV + KVK Screening</p>
                  </div>
                </div>

                <div className="col-span-6 overflow-hidden rounded-xl border border-slate-300 bg-white dark:border-slate-700 dark:bg-slate-900">
                  <img
                    src="/images/farmer-paddy-work.jpg"
                    alt="Farmer walking alongside green rice paddy field"
                    className="h-24 w-full object-cover"
                  />
                  <div className="p-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-900 dark:text-white">10 Languages</span>
                      <Globe className="h-4 w-4 text-[#166534] dark:text-[#84CC16]" />
                    </div>
                    <p className="mt-0.5 text-[11px] text-slate-500">EN · हिन्दी · മലയാളം + 7</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 3. Product Introduction + Scroll Based Velocity Showcase */}
      <section className="overflow-hidden py-14">
        <div className="mx-auto max-w-5xl px-4 text-center sm:px-6 lg:px-8">
          <h2 className="font-display text-2xl font-bold tracking-tight sm:text-4xl">
            {t('landing.introTitle')}
          </h2>
          <p className="mx-auto mt-3 max-w-3xl text-base leading-relaxed text-slate-600 dark:text-slate-300">
            {t('landing.introSubtitle')}
          </p>
        </div>

        <ScrollVelocityContainer className="mt-10 space-y-4 py-2">
          <ScrollVelocityRow
            baseVelocity={4}
            direction={1}
            className="font-display text-2xl font-extrabold uppercase tracking-tight text-[#166534]/85 dark:text-[#84CC16]/85 md:text-4xl"
          >
            <span className="mx-6">Precision Agronomy</span>
            <span className="mx-4 text-[#FACC15]">•</span>
            <span className="mx-6">Soil Health Card Science</span>
            <span className="mx-4 text-[#FACC15]">•</span>
            <span className="mx-6">Live IMD-Aligned Weather</span>
            <span className="mx-4 text-[#FACC15]">•</span>
            <span className="mx-6">AI Plant Screening</span>
            <span className="mx-4 text-[#FACC15]">•</span>
          </ScrollVelocityRow>

          <ScrollVelocityRow baseVelocity={3} direction={-1} className="py-2">
            <div className="flex items-center gap-4 px-2">
              {STOCK_GALLERY.map((img) => (
                <div
                  key={img.src}
                  className="h-32 w-56 shrink-0 overflow-hidden rounded-2xl border border-slate-300 shadow-sm dark:border-slate-800 sm:h-36 sm:w-64"
                >
                  <img src={img.src} alt={img.alt} className="h-full w-full object-cover" loading="lazy" />
                </div>
              ))}
            </div>
          </ScrollVelocityRow>
        </ScrollVelocityContainer>
      </section>

      {/* 4. Main AI Features (Bento Grid) */}
      <section id="features" className="mx-auto max-w-7xl px-4 pb-16 sm:px-6 lg:px-8">
        <h2 className="mb-8 font-display text-2xl font-bold tracking-tight sm:text-3xl">{t('landing.featuresTitle')}</h2>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {features.map((feat) => {
            const Icon = feat.icon
            return (
              <div key={feat.title} className={`bento-card p-6 ${feat.span}`}>
                <div className="mb-4 flex items-center justify-between">
                  <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-[#166534] dark:bg-emerald-950/70 dark:text-[#84CC16]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <span className="bento-pill">{feat.tag}</span>
                </div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">{feat.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">{feat.desc}</p>
              </div>
            )
          })}
        </div>
      </section>

      {/* 5. How It Works */}
      <section id="how-it-works" className="border-y border-slate-300 bg-white py-16 dark:border-slate-800 dark:bg-[#111827]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h2 className="mb-8 font-display text-2xl font-bold tracking-tight sm:text-3xl">{t('landing.howItWorksTitle')}</h2>
          <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
            {steps.map((step) => (
              <div key={step.title} className="bento-card bg-[#F8FAFC] p-6 dark:bg-slate-900">
                <h3 className="text-base font-bold text-[#166534] dark:text-[#84CC16]">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">{step.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 6. Supported Languages */}
      <section id="languages" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="bento-card p-6 sm:p-8">
          <div className="max-w-2xl">
            <h2 className="font-display text-2xl font-bold tracking-tight sm:text-3xl">{t('landing.languagesTitle')}</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300 sm:text-base">
              {t('landing.languagesSubtitle')}
            </p>
          </div>
          <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-5">
            {SUPPORTED_LANGUAGE_OPTIONS.map((lang) => {
              const active = lang.code === language
              return (
                <button
                  key={lang.code}
                  type="button"
                  onClick={() => setLanguage(lang.code, { explicit: true })}
                  aria-pressed={active}
                  className={`flex flex-col justify-between rounded-xl border p-3.5 text-left transition-all ${
                    active
                      ? 'border-[#166534] bg-emerald-50/80 ring-2 ring-[#166534]/20 dark:border-[#84CC16] dark:bg-emerald-950/30 dark:ring-[#84CC16]/25'
                      : 'border-slate-300 bg-[#F8FAFC] hover:border-[#166534]/50 dark:border-slate-800 dark:bg-slate-900'
                  }`}
                >
                  <span className="text-base font-bold text-slate-900 dark:text-white">
                    {lang.nativeName}
                  </span>
                  <div className="mt-1 flex items-center justify-between text-xs text-slate-500">
                    <span>{lang.name}</span>
                    <span className="font-semibold text-[#166534] dark:text-[#84CC16]">
                      {active ? '✓' : '100%'}
                    </span>
                  </div>
                </button>
              )
            })}
          </div>
        </div>
      </section>

      {/* 7. Benefits & 8. Platform Capabilities */}
      <section className="mx-auto grid max-w-7xl grid-cols-1 gap-6 px-4 pb-16 sm:px-6 lg:grid-cols-12 lg:px-8">
        <div className="bento-card p-6 sm:p-8 lg:col-span-6">
          <div className="mb-4 flex items-center gap-2 text-[#166534] dark:text-[#84CC16]">
            <ShieldCheck className="h-5 w-5" />
            <h2 className="font-display text-xl font-bold text-slate-900 dark:text-white">
              {t('landing.benefitsTitle')}
            </h2>
          </div>
          <ul className="space-y-3">
            {benefits.map((b) => (
              <li key={b} className="flex items-start gap-2.5 text-sm text-slate-700 dark:text-slate-300">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#166534] dark:text-[#84CC16]" />
                <span>{b}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="bento-card p-6 sm:p-8 lg:col-span-6">
          <h2 className="font-display text-xl font-bold">{t('landing.statsTitle')}</h2>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{t('landing.statsNote')}</p>
          <div className="mt-5 grid grid-cols-2 gap-3.5">
            {stats.map((st) => (
              <div key={st.label} className="rounded-xl border border-slate-300 bg-[#F8FAFC] p-4 dark:border-slate-800 dark:bg-slate-900">
                <div className="font-display text-2xl font-extrabold text-[#166534] dark:text-[#84CC16]">
                  {st.value}
                </div>
                <div className="mt-1 text-xs font-medium text-slate-600 dark:text-slate-300">{st.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 9. Call-to-action */}
      <section className="mx-auto max-w-7xl px-4 pb-16 sm:px-6 lg:px-8">
        <div className="rounded-3xl bg-[#14532D] px-6 py-10 text-white shadow-bento sm:px-10 sm:py-12">
          <div className="flex flex-col items-start justify-between gap-6 md:flex-row md:items-center">
            <div className="max-w-2xl">
              <h2 className="font-display text-2xl font-bold sm:text-3xl">{t('landing.ctaTitle')}</h2>
              <p className="mt-2 text-sm text-emerald-100 sm:text-base">{t('landing.ctaSubtitle')}</p>
            </div>
            <Link to={isAuthenticated ? '/dashboard' : '/auth?mode=register'}>
              <Button size="lg" className="shrink-0">
                <span>{t('landing.startFarming')}</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* 10. Footer */}
      <footer className="border-t border-slate-300 bg-white py-8 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-[#111827] dark:text-slate-400">
        <div className="mx-auto max-w-5xl space-y-1 px-4">
          <p>{t('landing.footerCopy')}</p>
          <p className="text-[11px] text-slate-400">
            Agricultural photography sourced from Wikimedia Commons under CC0 1.0 Universal Public Domain Dedication.
          </p>
        </div>
      </footer>
    </div>
  )
}
