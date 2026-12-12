import { useId, useLayoutEffect, useRef } from "react"
import type { ReactNode } from "react"
import { X } from "lucide-react"
import { motion } from "motion/react"
import type { HTMLMotionProps } from "motion/react"

export function Button({ variant = "quiet", className = "", type = "button", ...props }:
  HTMLMotionProps<"button"> & { variant?: "quiet" | "primary" | "icon" | "secondary" }) {
  return (
    <motion.button
      type={type}
      className={`button button--${variant} ${className}`}
      whileHover={props.disabled ? undefined : { y: -1 }}
      whileTap={props.disabled ? undefined : { scale: 0.98 }}
      transition={{ duration: 0.16, ease: "easeOut" }}
      {...props}
    />
  )
}

export function Dialog({ title, placement = "center", size = "standard", className, close, children }: {
  title: string
  placement?: "center" | "left" | "right"
  size?: "standard" | "wide"
  className?: string
  close: () => void
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useLayoutEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
    return () => dialog?.close()
  }, [])

  return (
    <dialog ref={ref} className={`dialog dialog--${placement} dialog--${size}${className ? ` ${className}` : ""}`} aria-labelledby={titleId}
      onClick={(event) => { if (event.target === event.currentTarget) ref.current?.close() }}
      onClose={() => { if (!ref.current?.open) close() }}>
      <motion.div className="dialog-content"
        initial={placement === "center" ? { opacity: 0, y: 10 } : { opacity: 0, x: placement === "left" ? -22 : 22 }}
        animate={{ opacity: 1, x: 0, y: 0 }}>
        <header className="dialog-header">
          <h2 id={titleId}>{title}</h2>
          <form method="dialog">
            <Button variant="icon" type="submit" aria-label={`Close ${title.toLowerCase()}`} autoFocus>
              <X aria-hidden="true" size={19} />
            </Button>
          </form>
        </header>
        {children}
      </motion.div>
    </dialog>
  )
}

export function EmptyState({ icon, title, description, action, compact = false }: {
  icon: ReactNode
  title: string
  description: string
  action?: ReactNode
  compact?: boolean
}) {
  return (
    <section className={`empty-state-card${compact ? " empty-state-card--compact" : ""}`}>
      <span className="empty-state-icon" aria-hidden="true">{icon}</span>
      <div className="empty-state-copy">
        <strong>{title}</strong>
        <p>{description}</p>
        {action ? <div className="empty-state-action">{action}</div> : null}
      </div>
    </section>
  )
}
