import { motion } from 'framer-motion'
import { cn } from '@/lib/utils'

interface CardProps {
  children: React.ReactNode
  className?: string
  hover?: boolean
  glass?: boolean
  onClick?: () => void
}

export function Card({ children, className, hover = false, glass = false, onClick }: CardProps) {
  const Component = onClick ? motion.button : motion.div
  
  return (
    <Component
      className={cn(
        'rounded-2xl p-6 border border-white/5',
        glass ? 'glass' : 'bg-surface',
        hover && 'hover:bg-surface-hover transition-colors cursor-pointer',
        className
      )}
      whileHover={hover ? { scale: 1.02 } : undefined}
      whileTap={onClick ? { scale: 0.98 } : undefined}
      onClick={onClick}
    >
      {children}
    </Component>
  )
}

export function GlassCard({ children, className, ...props }: CardProps) {
  return (
    <Card glass className={className} {...props}>
      {children}
    </Card>
  )
}

