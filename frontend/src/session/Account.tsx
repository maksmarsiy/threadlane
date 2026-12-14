import { useState } from 'react'
import { Check, ChevronDown } from 'lucide-react'
import { Avatar, Dialog } from '../ui/Common'
import { useSession } from './Session'
import s from './Account.module.css'

export const demos =
  import.meta.env.MODE === 'demo'
    ? [
        { name: 'Диана', key: 'test' },
        { name: 'Максим', key: 'demo-mikhail' },
        { name: 'Ольга', key: 'demo-olga' },
      ]
    : []

function Choices({ select, active }: { select: (key: string) => void; active?: string }) {
  return (
    <>
      <div className={s.choices}>
        {demos.map(({ name, key }, i) => (
          <button key={name} onClick={() => select(key)} aria-pressed={name === active}>
            <Avatar person={{ name, id: i + 1 }} size={36} />
            {name === active && <Check />}
            <span>{name}</span>
          </button>
        ))}
      </div>
      <p className={s.note}>Только в демонстрационном окружении.</p>
    </>
  )
}

export function Login({ select, expired }: { select: (key: string) => void; expired: boolean }) {
  return (
    <main className={s.login}>
      <span className="logo" role="img" aria-label="Threadlane" />
      <h1>{demos.length ? 'Выберите демо-пользователя' : 'Вход по ключу API'}</h1>
      {expired && (
        <p role="alert" className="error">
          Ключ недействителен. Войдите снова.
        </p>
      )}
      {demos.length ? (
        <Choices select={select} />
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault()
            const input = event.currentTarget.elements.namedItem('credential') as HTMLInputElement
            select(input.value.trim())
          }}
        >
          <label>
            Ключ API
            <input autoComplete="off" type="password" name="credential" required pattern="[^\s]+" />
          </label>
          <button className="btn primary">Войти</button>
        </form>
      )}
    </main>
  )
}

export function Account({ active }: { active?: string }) {
  const { me, change } = useSession()
  const [open, setOpen] = useState(false)
  return (
    <>
      <button
        className={s.account}
        aria-haspopup={active ? 'dialog' : undefined}
        onClick={() => (active ? setOpen(true) : change(''))}
      >
        <Avatar person={me} size={24} />
        <span>
          {active ? 'Демо: ' : ''}
          {me.name}
        </span>
        {active ? <ChevronDown /> : <span>Выйти</span>}
      </button>
      {open && (
        <Dialog compact title="Выберите демо-пользователя" onClose={() => setOpen(false)}>
          <Choices
            active={active}
            select={(key) => {
              if (demos.find((d) => d.key === key)?.name === active) setOpen(false)
              else change(key)
            }}
          />
        </Dialog>
      )}
    </>
  )
}
