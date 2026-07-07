import * as React from 'react'
import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const typographyVariants = cva('', {
  variants: {
    variant: {
      display: 'scroll-m-20 text-4xl font-bold tracking-tight lg:text-5xl',
      h1: 'scroll-m-20 text-3xl font-bold tracking-tight',
      h2: 'scroll-m-20 border-b pb-2 text-2xl font-semibold tracking-tight',
      h3: 'scroll-m-20 text-xl font-semibold tracking-tight',
      h4: 'scroll-m-20 text-lg font-semibold tracking-tight',
      lead: 'text-lg text-muted-foreground',
      p: 'leading-7',
      large: 'text-base font-semibold',
      small: 'text-sm font-medium leading-none',
      muted: 'text-sm text-muted-foreground',
      caption: 'text-xs font-medium uppercase tracking-wider text-muted-foreground',
    },
  },
  defaultVariants: {
    variant: 'p',
  },
})

const defaultTags: Record<string, keyof React.JSX.IntrinsicElements> = {
  display: 'h1',
  h1: 'h1',
  h2: 'h2',
  h3: 'h3',
  h4: 'h4',
  lead: 'p',
  p: 'p',
  large: 'div',
  small: 'small',
  muted: 'p',
  caption: 'span',
}

export interface TypographyProps
  extends React.HTMLAttributes<HTMLElement>,
    VariantProps<typeof typographyVariants> {
  asChild?: boolean
  as?: keyof React.JSX.IntrinsicElements
}

export const Typography = React.forwardRef<HTMLElement, TypographyProps>(
  ({ className, variant, as, asChild = false, ...props }, ref) => {
    const Comp = (asChild ? Slot : as ?? defaultTags[variant ?? 'p']) as React.ElementType
    return (
      <Comp ref={ref} className={cn(typographyVariants({ variant }), className)} {...props} />
    )
  }
)
Typography.displayName = 'Typography'

export { typographyVariants }
