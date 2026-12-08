/*
From Uiverse.io by zanina-yassine - https://uiverse.io/zanina-yassine/afraid-eel-50
MIT License, Copyright (c) zanina-yassine (Yassine Zanina)
*/
import { useId } from 'react'
import { Moon, Sun } from 'lucide-react'
import { useTheme } from '@/lib/theme'

export function ThemeToggleSwitch() {
  const { theme, toggleTheme } = useTheme()
  const id = useId()
  const isDark = theme === 'dark'

  return (
    <div className="uiverse-theme-container" title={isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode'}>
      <input
        type="checkbox"
        className="uiverse-theme-checkbox"
        id={id}
        checked={isDark}
        onChange={toggleTheme}
        aria-label="Toggle dark and light mode"
      />
      <label className="uiverse-theme-switch" htmlFor={id}>
        <span className="uiverse-theme-slider">
          {isDark ? (
            <Moon className="h-3.5 w-3.5 text-slate-800" />
          ) : (
            <Sun className="h-3.5 w-3.5 text-amber-500" />
          )}
        </span>
      </label>
    </div>
  )
}
