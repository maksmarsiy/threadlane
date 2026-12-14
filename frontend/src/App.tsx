import { useState, useEffect } from 'react'
import { Route, Routes, Navigate, useLocation, useNavigate } from 'react-router'
import { SessionProvider } from './session/Session'
import { demos, initialDemoKey, Login, rememberDemoUser } from './session/Account'
import { Header } from './ui/Header'
import { Dialog } from './ui/Common'
import { Composer } from './composer/Composer'
import { useDraft } from './composer/useDraft'
import { Feed } from './feed/Feed'
import { ProfilePage } from './profile/ProfilePage'
import s from './feed/Feed.module.css'

function Workspace({ active }: { active?: string }) {
  const [editing, setEditing] = useState(false)
  const [notice, setNotice] = useState('')
  useEffect(() => {
    if (!notice) return
    const timeout = window.setTimeout(() => setNotice(''), 4000)
    return () => window.clearTimeout(timeout)
  }, [notice])
  const navigate = useNavigate()
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
    document.title = pathname === '/' ? 'Лента · Threadlane' : 'Профиль · Threadlane'
  }, [pathname])
  const draft = useDraft(() => {
    setEditing(false)
    setNotice('Публикация добавлена')
    if (pathname !== '/') void navigate('/')
    window.scrollTo(0, 0)
  })
  function write() {
    setEditing(true)
    setNotice('')
  }
  return (
    <>
      <Header write={write} active={active} />
      <Routes>
        <Route
          path="/"
          element={
            <main>
              <div className={s.intro}>
                <div className={s.head}>
                  <small>THREADLANE / ЛЕНТА</small>
                  <h1 id="feed-title" tabIndex={-1}>
                    Лента
                  </h1>
                  <p>Сначала больше лайков</p>
                  <span className="mark" />
                </div>
                <Composer draft={draft} expand={write} />
              </div>
              <div role="status" className={s.notice}>
                {notice}
              </div>
              <Feed />
            </main>
          }
        />
        <Route path="/profile/:id" element={<ProfilePage write={write} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      {editing && (
        <Dialog title="Новая публикация" onClose={() => setEditing(false)}>
          <Composer draft={draft} />
        </Dialog>
      )}
    </>
  )
}

export function App() {
  const [session, setSession] = useState(() => ({
    key: initialDemoKey(),
    revision: 0,
    expired: false,
  }))
  function select(key: string, expired = false) {
    rememberDemoUser(key)
    setSession((old) => ({ key, expired, revision: old.revision + 1 }))
  }
  if (!session.key) return <Login select={select} expired={session.expired} />
  return (
    <SessionProvider key={session.revision} credential={session.key} change={select}>
      <Workspace active={demos.find((demo) => demo.key === session.key)?.name} />
    </SessionProvider>
  )
}
