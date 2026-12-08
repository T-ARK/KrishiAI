import React, { useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  Bot,
  CloudSun,
  FlaskConical,
  LayoutDashboard,
  Leaf,
  LogOut,
  Sprout,
  Store,
  Tractor,
  UserCheck,
  X,
} from 'lucide-react'
import { AnimatedGridPattern } from '@/components/ui/animated-grid-pattern'
import { GitHubStarButton } from '@/components/ui/GitHubStarButton'
import { MobileMenuToggle } from '@/components/ui/MobileMenuToggle'
import { ThemeToggleSwitch } from '@/components/ui/ThemeToggleSwitch'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { LanguageSelector } from './LanguageSelector'

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)

  const navItems = [
    { to: '/dashboard', label: t('nav.dashboard'), icon: LayoutDashboard },
    { to: '/assistant', label: t('nav.assistant'), icon: Bot },
    { to: '/plant-doctor', label: t('nav.plantDoctor'), icon: Leaf },
    { to: '/weather', label: t('nav.weather'), icon: CloudSun },
    { to: '/crop-advisor', label: t('nav.cropAdvisor'), icon: Sprout },
    { to: '/soil-advisor', label: t('nav.soilAdvisor'), icon: FlaskConical },
    { to: '/market', label: t('nav.market'), icon: Store },
    { to: '/farms', label: t('nav.farms'), icon: Tractor },
    { to: '/onboarding', label: t('nav.onboarding'), icon: UserCheck },
  ]

  const handleLogout = async () => {
    await logout()
    navigate('/auth')
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <Link to="/dashboard" className="mb-6 flex items-center gap-2.5 px-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#166534] text-white shadow-sm dark:bg-[#84CC16] dark:text-slate-950">
            <Sprout className="h-5 w-5" />
          </div>
          <div>
            <span className="block font-display text-base font-extrabold tracking-tight text-slate-900 dark:text-white">
              {t('common.brand')}
            </span>
            <span className="block text-[11px] font-medium text-slate-500 dark:text-slate-400">
              {user?.district}, {user?.state}
            </span>
          </div>
        </Link>

        <nav className="space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all',
                    isActive
                      ? 'bg-[#166534] text-white shadow-sm dark:bg-[#84CC16] dark:text-slate-950'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800/80 dark:hover:text-white',
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            )
          })}
        </nav>
      </div>

      <div className="space-y-3 border-t border-slate-300 pt-4 dark:border-slate-800">
        <div className="flex items-center justify-between px-3 py-1">
          <span className="text-xs font-semibold text-slate-600 dark:text-slate-300">
            {t('common.theme')}
          </span>
          <ThemeToggleSwitch />
        </div>

        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40"
        >
          <LogOut className="h-4 w-4" />
          <span>{t('common.logout')}</span>
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen bg-[#F8FAFC] dark:bg-[#0B1220]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-[#166534] focus:px-4 focus:py-2 focus:text-xs focus:font-bold focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>
      {/* Desktop Sidebar */}
      <aside
        aria-label="Primary navigation"
        className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-slate-300 bg-white dark:border-slate-800 dark:bg-[#111827] lg:block"
      >
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 h-full w-72 bg-white shadow-xl dark:bg-[#111827]">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-3 rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Close navigation"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebarContent}
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="relative min-h-screen overflow-hidden lg:pl-64">
        <AnimatedGridPattern
          numSquares={40}
          maxOpacity={0.3}
          duration={4}
          repeatDelay={0.8}
          className="fill-green-400/35 stroke-green-400/30 [mask-image:radial-gradient(900px_circle_at_top_center,white,transparent)] dark:fill-lime-400/20 dark:stroke-lime-400/15"
        />
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-2 border-b border-slate-300 bg-white/85 px-4 backdrop-blur-md dark:border-slate-800 dark:bg-[#111827]/85 sm:px-6">
          <div className="flex items-center gap-3">
            <MobileMenuToggle checked={mobileOpen} onChange={setMobileOpen} />
            <span className="text-sm font-semibold text-slate-700 dark:text-slate-200 lg:hidden">
              {t('common.brand')}
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            <LanguageSelector />
            <div className="hidden sm:inline-flex">
              <ThemeToggleSwitch />
            </div>
            <div className="hidden items-center gap-2 rounded-xl border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 md:flex">
              <span className="h-2 w-2 rounded-full bg-[#84CC16]" />
              <span>{user?.name}</span>
            </div>
            <GitHubStarButton />
          </div>
        </header>

        <main
          id="main-content"
          tabIndex={-1}
          className="relative z-10 mx-auto max-w-[1440px] p-4 focus:outline-none sm:p-6 lg:p-8"
        >
          {children}
        </main>
      </div>
    </div>
  )
}
