/*
From Uiverse.io by Yaseen549 - https://uiverse.io/Yaseen549/stale-frog-25
MIT License, Copyright (c) Yaseen549 (Yaseen)
*/
import React from 'react'
import { cn } from '@/lib/utils'

export { Button, type ButtonProps } from './Button'

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('bento-card p-5 sm:p-6', className)} {...props} />
}

export function CardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('mb-4 flex items-start justify-between gap-3', className)} {...props} />
}

export function CardTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn('text-base font-bold tracking-tight text-slate-900 dark:text-slate-100', className)}
      {...props}
    />
  )
}

export function CardDescription({ className, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn('text-sm text-slate-500 dark:text-slate-400', className)} {...props} />
}

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, placeholder = 'Enter value...', ...props }, ref) => (
    <input
      ref={ref}
      placeholder={placeholder}
      className={cn(
        'uiverse-neumorphic-input block min-h-[2.75rem] h-auto w-full min-w-0 text-ellipsis placeholder:text-slate-500 disabled:cursor-not-allowed disabled:opacity-50 dark:placeholder:text-slate-400',
        className,
      )}
      {...props}
    />
  ),
)
Input.displayName = 'Input'

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, placeholder = 'Describe here...', ...props }, ref) => (
  <textarea
    ref={ref}
    placeholder={placeholder}
    className={cn(
      'uiverse-neumorphic-input block min-h-[104px] w-full min-w-0 py-2.5 leading-relaxed placeholder:text-slate-500 disabled:cursor-not-allowed disabled:opacity-50 dark:placeholder:text-slate-400',
      className,
    )}
    {...props}
  />
))
Textarea.displayName = 'Textarea'

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, ...props }, ref) => (
    <select
      ref={ref}
      className={cn(
        'uiverse-neumorphic-input block min-h-[2.75rem] h-auto w-full min-w-0 cursor-pointer pr-9 truncate disabled:cursor-not-allowed disabled:opacity-50',
        className,
      )}
      {...props}
    />
  ),
)
Select.displayName = 'Select'

export function DistrictSelect({
  id,
  state,
  statesMap,
  value,
  onChange,
  className,
  required = true,
  ariaLabel,
}: {
  id?: string
  state: string
  statesMap: Record<string, string[]>
  value: string
  onChange: (value: string) => void
  className?: string
  required?: boolean
  ariaLabel?: string
}) {
  const list = statesMap[state] || []
  const needsFallback = Boolean(value && !list.includes(value))
  return (
    <Select
      id={id}
      required={required}
      aria-label={ariaLabel}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={className}
    >
      {needsFallback && (
        <option key={value} value={value}>
          {value}
        </option>
      )}
      {list.map((district) => (
        <option key={district} value={district}>
          {district}
        </option>
      ))}
    </Select>
  )
}

export function Badge({
  className,
  variant = 'default',
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  variant?: 'default' | 'green' | 'amber' | 'red' | 'blue' | 'outline'
}) {
  const styles = {
    default: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200',
    green: 'bg-emerald-50 text-[#166534] border border-emerald-200 dark:bg-emerald-950/60 dark:text-lime-400 dark:border-emerald-800',
    amber: 'bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800',
    red: 'bg-red-50 text-red-700 border border-red-200 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800',
    blue: 'bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800',
    outline: 'border border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300',
  }
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold',
        styles[variant],
        className,
      )}
      {...props}
    />
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-xl bg-slate-200/80 dark:bg-slate-800', className)} />
}
