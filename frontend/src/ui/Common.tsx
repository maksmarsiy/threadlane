import {
  useId,
  useLayoutEffect,
  useRef,
  type CSSProperties,
  type KeyboardEventHandler,
  type ReactNode,
} from 'react'
import { X } from 'lucide-react'
import type { Person } from '../api'
import s from './Common.module.css'

export function Avatar({ person, size = 42 }: { person: Person; size?: number }) {
  return (
    <span
      className={s.avatar}
      data-tone={(person.id - 1) % 3}
      style={{ '--size': size + 'px' } as CSSProperties}
      aria-hidden="true"
    >
      {Array.from(person.name.trim())[0]?.toUpperCase()}
    </span>
  )
}

export function Loading() {
  return (
    <section className={s.loading} aria-busy="true" aria-label="Загрузка">
      <span />
      <span />
      <span />
      Загрузка…
    </section>
  )
}

export function Failure({ children, retry }: { children: ReactNode; retry?: () => void }) {
  return (
    <div className={s.failure}>
      <p role="alert">{children}</p>
      {retry && (
        <button className="btn" onClick={retry}>
          Повторить
        </button>
      )}
    </div>
  )
}

type DialogProps = {
  title: string
  children: ReactNode
  onClose: () => void
  compact?: boolean
  onKeyDown?: KeyboardEventHandler<HTMLDialogElement>
}
export function Dialog({ title, children, onClose, compact, onKeyDown }: DialogProps) {
  const id = useId()
  const ref = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const dialog = ref.current!
    const trigger = document.activeElement
    dialog.showModal()
    dialog.querySelector<HTMLElement>('[data-initial]')?.focus()
    return () => {
      dialog.close()
      if (trigger instanceof HTMLElement && trigger.isConnected)
        trigger.focus({ preventScroll: true })
    }
  }, [])
  return (
    <dialog
      onKeyDown={onKeyDown}
      aria-labelledby={id}
      ref={ref}
      className={compact ? s.compact : undefined}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <div className={s.content}>
        <div className={s.title}>
          <h2 id={id} aria-live="polite">
            {title}
          </h2>
          <button className="icon" aria-label="Закрыть" onClick={onClose}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}
