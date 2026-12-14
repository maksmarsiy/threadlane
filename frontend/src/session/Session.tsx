import { createContext, useContext, useRef, useState, type ReactNode } from 'react'
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { createApi, message, type Api, type Profile } from '../api'
import { Failure, Loading } from '../ui/Common'

type Session = { api: Api; me: Profile; change: (key: string) => void }
const Context = createContext<Session | null>(null)
export function useSession() {
  const session = useContext(Context)
  if (!session) throw new Error('Нет активного сеанса')
  return session
}

type Props = {
  credential: string
  change: (key: string, expired?: boolean) => void
  children: ReactNode
}
export function SessionProvider({ credential, change, children }: Props) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: false, networkMode: 'always', refetchOnWindowFocus: false },
          mutations: { retry: false, networkMode: 'always' },
        },
      }),
  )
  const [api] = useState(() => createApi(credential, () => end('', true)))
  const [leaving, setLeaving] = useState(false)
  const closing = useRef(false)
  function end(key: string, expired = false) {
    if (closing.current) return
    closing.current = true
    setLeaving(true)
    const writes = api.close()
    client.clear()
    void writes.then(() => change(key, expired))
  }
  if (leaving)
    return (
      <main>
        <Loading />
      </main>
    )
  return (
    <QueryClientProvider client={client}>
      <Identity api={api} change={end}>
        {children}
      </Identity>
    </QueryClientProvider>
  )
}

function Identity({
  api,
  change,
  children,
}: {
  api: Api
  change: Session['change']
  children: ReactNode
}) {
  const me = useQuery({
    queryKey: ['profile', 'me'],
    queryFn: ({ signal }) => api.profile('me', signal),
  })
  if (!me.data)
    return (
      <main>
        <span className="logo" />
        {me.error ? <Failure retry={() => me.refetch()}>{message(me.error)}</Failure> : <Loading />}
        {me.error && (
          <button className="btn" onClick={() => change('')}>
            Сменить пользователя
          </button>
        )}
      </main>
    )
  return <Context.Provider value={{ api, me: me.data, change }}>{children}</Context.Provider>
}
