import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AppShell } from '@/components/layout/AppShell'
import { ProtectedRoute } from '@/components/layout/ProtectedRoute'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { SpeederLoader } from '@/components/ui/SpeederLoader'
import { AuthProvider } from '@/lib/auth'
import { I18nProvider, useI18n } from '@/lib/i18n'
import { ThemeProvider } from '@/lib/theme'

const AssistantPage = lazy(() =>
  import('@/pages/AssistantPage').then(({ AssistantPage }) => ({ default: AssistantPage })),
)
const CropAdvisorPage = lazy(() =>
  import('@/pages/CropAdvisorPage').then(({ CropAdvisorPage }) => ({ default: CropAdvisorPage })),
)
const DashboardPage = lazy(() =>
  import('@/pages/DashboardPage').then(({ DashboardPage }) => ({ default: DashboardPage })),
)
const FarmsPage = lazy(() =>
  import('@/pages/FarmsPage').then(({ FarmsPage }) => ({ default: FarmsPage })),
)
const LandingPage = lazy(() =>
  import('@/pages/LandingPage').then(({ LandingPage }) => ({ default: LandingPage })),
)
const MarketPage = lazy(() =>
  import('@/pages/MarketPage').then(({ MarketPage }) => ({ default: MarketPage })),
)
const OnboardingPage = lazy(() =>
  import('@/pages/OnboardingPage').then(({ OnboardingPage }) => ({ default: OnboardingPage })),
)
const PlantDoctorPage = lazy(() =>
  import('@/pages/PlantDoctorPage').then(({ PlantDoctorPage }) => ({ default: PlantDoctorPage })),
)
const SoilAdvisorPage = lazy(() =>
  import('@/pages/SoilAdvisorPage').then(({ SoilAdvisorPage }) => ({ default: SoilAdvisorPage })),
)
const WeatherPage = lazy(() =>
  import('@/pages/WeatherPage').then(({ WeatherPage }) => ({ default: WeatherPage })),
)

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 60 * 1000,
    },
  },
})

function ProtectedShellPage({ children }: { children: React.ReactNode }) {
  return (
    <ProtectedRoute>
      <AppShell>{children}</AppShell>
    </ProtectedRoute>
  )
}

function RouteLoader() {
  const { t } = useI18n()
  return <SpeederLoader label={t('common.loading')} />
}

export default function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <I18nProvider>
            <AuthProvider>
              <BrowserRouter>
                <Suspense fallback={<RouteLoader />}>
                  <Routes>
                    <Route path="/" element={<LandingPage />} />
                    <Route path="/auth" element={<Navigate to="/dashboard" replace />} />
                    <Route
                      path="/onboarding"
                      element={
                        <ProtectedShellPage>
                          <OnboardingPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route
                      path="/dashboard"
                      element={
                        <ProtectedShellPage>
                          <DashboardPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route
                      path="/assistant"
                      element={
                        <ProtectedShellPage>
                          <AssistantPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route
                      path="/plant-doctor"
                      element={
                        <ProtectedShellPage>
                          <PlantDoctorPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route
                      path="/weather"
                      element={
                        <ProtectedShellPage>
                          <WeatherPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route
                      path="/crop-advisor"
                      element={
                        <ProtectedShellPage>
                          <CropAdvisorPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route
                      path="/soil-advisor"
                      element={
                        <ProtectedShellPage>
                          <SoilAdvisorPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route
                      path="/market"
                      element={
                        <ProtectedShellPage>
                          <MarketPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route
                      path="/farms"
                      element={
                        <ProtectedShellPage>
                          <FarmsPage />
                        </ProtectedShellPage>
                      }
                    />
                    <Route path="*" element={<Navigate to="/" replace />} />
                  </Routes>
                </Suspense>
              </BrowserRouter>
            </AuthProvider>
          </I18nProvider>
        </ThemeProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  )
}
