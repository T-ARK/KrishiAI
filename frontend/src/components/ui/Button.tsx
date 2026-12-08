/*
From Uiverse.io by xueyuantan - https://uiverse.io/xueyuantan/rotten-pig-19
MIT License, Copyright (c) xueyuantan (????)
*/
import React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl text-sm font-semibold transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#166534] disabled:pointer-events-none disabled:opacity-50',
  {
    variants: {
      variant: {
        outline:
          'border border-slate-300 bg-white text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-slate-800',
        ghost:
          'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white',
        accent: 'bg-[#FACC15] text-slate-950 hover:bg-yellow-300 shadow-sm',
        destructive: 'bg-red-600 text-white hover:bg-red-700',
      },
      size: {
        default: 'h-10 px-4 py-2',
        sm: 'h-8 rounded-lg px-3 text-xs',
        lg: 'h-12 rounded-xl px-6 text-base',
      },
    },
    defaultVariants: {
      size: 'default',
    },
  },
)

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    Omit<VariantProps<typeof buttonVariants>, 'variant'> {
  variant?: 'default' | 'outline' | 'ghost' | 'accent' | 'destructive'
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'default', size = 'default', children, ...props }, ref) => {
    if (variant === 'default' || !variant) {
      const sizeCls = size === 'lg' ? 'uiverse-rotten-lg' : size === 'sm' ? 'uiverse-rotten-sm' : ''
      return (
        <button ref={ref} className={cn('uiverse-rotten-pig-btn', sizeCls, className)} {...props}>
          {children}
        </button>
      )
    }

    return (
      <button ref={ref} className={cn(buttonVariants({ variant, size, className }))} {...props}>
        {children}
      </button>
    )
  },
)
Button.displayName = 'Button'
