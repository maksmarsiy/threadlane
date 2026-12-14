import { useEffect, useState } from 'react'
import { Moon, Sun, TextAlignStart, Plus, User } from 'lucide-react'
import { NavLink, Link } from 'react-router'
import { useSession } from '../session/Session'
import { Account } from '../session/Account'
import s from './Header.module.css'

function Theme() {
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === 'dark')
  useEffect(() => {
    const media = matchMedia('(prefers-color-scheme: dark)')
    function sync() {
      try {
        if (localStorage.getItem('theme')) return
      } catch {
        /* Настройки могут быть недоступны. */
      }
      setDark(media.matches)
    }
    media.addEventListener('change', sync)
    return () => media.removeEventListener('change', sync)
  }, [])
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  }, [dark])
  return (
    <button
      className="icon"
      aria-label="Тёмная тема"
      aria-pressed={dark}
      onClick={() => {
        setDark(!dark)
        try {
          localStorage.setItem('theme', dark ? 'light' : 'dark')
        } catch {
          /* Тема сохранится в памяти. */
        }
      }}
    >
      {dark ? <Sun /> : <Moon />}
    </button>
  )
}

export function Header({ write, active }: { write: () => void; active?: string }) {
  const { me } = useSession()
  return (
    <header className={s.header}>
      <Link className="logo" aria-label="Threadlane" to="/" />
      <nav aria-label="Разделы">
        <NavLink to="/">
          <TextAlignStart />
          Лента
        </NavLink>
        <button onClick={write}>
          <Plus />
          Написать
        </button>
        <NavLink to={'/profile/' + me.id}>
          <User />
          <span className={s.desktop}>Мой профиль</span>
          <span className={s.mobile}>Профиль</span>
        </NavLink>
      </nav>
      <div className={s.controls}>
        <Theme />
        <Account active={active} />
      </div>
    </header>
  )
}
