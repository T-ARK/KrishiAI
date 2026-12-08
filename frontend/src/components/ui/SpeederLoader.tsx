/*
From Uiverse.io by anand_4957 - https://uiverse.io/anand_4957/moody-ladybug-99
MIT License, Copyright (c) anand_4957 (Anand Kotadiya)
*/
export function SpeederLoader({ label }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-6">
      <div className="uiverse-speeder-stage" role="status" aria-label={label || 'Loading'}>
        <div className="uiverse-speeder-loader">
          <span>
            <span />
            <span />
            <span />
            <span />
          </span>
          <div className="uiverse-speeder-base">
            <span />
            <div className="uiverse-speeder-face" />
          </div>
        </div>
        <div className="uiverse-longfazers">
          <span />
          <span />
          <span />
          <span />
        </div>
      </div>
      {label && (
        <p className="mt-2 text-xs font-semibold tracking-wide text-slate-600 dark:text-slate-300">
          {label}
        </p>
      )}
    </div>
  )
}
