import React from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'
import { Button } from './Button'

interface ErrorBoundaryState {
  hasError: boolean
  message: string
}

const GENERIC_ERROR_MESSAGE =
  'An unexpected interface error occurred. Please reload KrishiAI to continue.'

export class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { hasError: false, message: '' }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: import.meta.env.DEV
        ? error?.message || GENERIC_ERROR_MESSAGE
        : GENERIC_ERROR_MESSAGE,
    }
  }

  render() {
    if (!this.state.hasError) {
      return this.props.children
    }
    return (
      <div
        role="alert"
        className="flex min-h-screen items-center justify-center bg-[#F8FAFC] p-6 dark:bg-[#0B1220]"
      >
        <div className="bento-card max-w-md space-y-4 p-6 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-red-50 text-red-600 dark:bg-red-950/60 dark:text-red-400">
            <AlertTriangle className="h-6 w-6" aria-hidden="true" />
          </div>
          <h1 className="font-display text-xl font-bold text-slate-900 dark:text-white">
            Something went wrong
          </h1>
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            {this.state.message}
          </p>
          <div className="flex justify-center gap-2.5 pt-2">
            <Button
              type="button"
              onClick={() => {
                this.setState({ hasError: false, message: '' })
                window.location.assign('/')
              }}
              className="gap-1.5"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" /> Reload KrishiAI
            </Button>
          </div>
        </div>
      </div>
    )
  }
}
