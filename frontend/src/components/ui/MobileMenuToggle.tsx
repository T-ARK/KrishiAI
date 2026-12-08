/*
From Uiverse.io by vinodjangid07 - https://uiverse.io/vinodjangid07/tame-eagle-29
MIT License, Copyright (c) vinodjangid07 (Vinod Jangid)
*/
import { useId } from 'react'

export function MobileMenuToggle({
  checked,
  onChange,
}: {
  checked: boolean
  onChange: (next: boolean) => void
}) {
  const id = useId()

  return (
    <div className="inline-flex items-center lg:hidden">
      <input
        id={id}
        type="checkbox"
        className="uiverse-hamburger-checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        aria-label="Toggle navigation menu"
      />
      <label className="uiverse-hamburger-toggle" htmlFor={id}>
        <div className="uiverse-hamburger-bars uiverse-bar1" />
        <div className="uiverse-hamburger-bars uiverse-bar2" />
        <div className="uiverse-hamburger-bars uiverse-bar3" />
      </label>
    </div>
  )
}
