import type { ReactNode } from 'react'

/** Stands in for the live-captured video and photos, which come later. */
export default function PhotoPlaceholder({
  hue,
  label,
  large = false,
  children,
}: {
  hue: number
  label: string
  large?: boolean
  children?: ReactNode
}) {
  return (
    <div
      className={`photo${large ? ' photo-large' : ''}`}
      style={{
        background: `linear-gradient(135deg, hsl(${hue} 55% 78%), hsl(${(hue + 40) % 360} 50% 62%))`,
      }}
    >
      <svg viewBox="0 0 64 64" className="photo-icon" aria-hidden>
        <path d="M8 30 32 10l24 20v24a2 2 0 0 1-2 2H40V40H24v16H10a2 2 0 0 1-2-2Z" />
      </svg>
      <span className="photo-label">{label}</span>
      {children}
    </div>
  )
}
