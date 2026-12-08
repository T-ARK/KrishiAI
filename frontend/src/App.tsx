import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AppShell } from '@/components/layout/AppShell'
import { ProtectedRoute } from '@/components/layout/ProtectedRoute'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { AuthProvider } from '@/lib/auth'
import { I18nProvider } from '@/lib/i18n'
import { ThemeProvider } from '@/lib/theme'
import { AssistantPage } from '@/pages/AssistantPage'
import { AuthPage } from '@/pages/AuthPage'
import { CropAdvisorPage } from '@/pages/CropAdvisorPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { FarmsPage } from '@/pages/FarmsPage'
import { LandingPage } from '@/pages/LandingPage'
import { MarketPage } from '@/pages/MarketPage'
import { OnboardingPage } from '@/pages/OnboardingPage'
import { PlantDoctorPage } from '@/pages/PlantDoctorPage'
import { SoilAdvisorPage } from '@/pages/SoilAdvisorPage'
import { WeatherPage } from '@/pages/WeatherPage'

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

export default function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <I18nProvider>
          <AuthProvider>
            <BrowserRouter>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/auth" element={<AuthPage />} />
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
            </BrowserRouter>
          </AuthProvider>
        </I18nProvider>
      </ThemeProvider>
    </QueryClientProvider>
    </ErrorBoundary>
  )
}
