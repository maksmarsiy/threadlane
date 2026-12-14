import { refreshFeed } from '../feed/queries'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, ArrowRight, Plus } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { ApiError, message, UnknownMutationError, type Person, type Profile } from '../api'
import { useSession } from '../session/Session'
import { Avatar, Failure, Loading } from '../ui/Common'
import s from './Profile.module.css'

function People({ title, people }: { title: string; people: Person[] }) {
  return (
    <section>
      <div className={s.title}>
        <h2>{title}</h2>
        <span>{people.length}</span>
      </div>
      {people.length ? (
        <ul>
          {people.map((person) => (
            <li key={person.id}>
              <Link to={'/profile/' + person.id}>
                <Avatar person={person} size={32} />
                {person.name}
                <ArrowRight />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p>Список пока пуст</p>
      )}
    </section>
  )
}

function Relations({ profile }: { profile: Profile }) {
  const { me, api } = useSession()
  const client = useQueryClient()
  const following = profile.followers.some((person) => person.id === me.id)
  const refresh = () =>
    Promise.all([client.invalidateQueries({ queryKey: ['profile'] }), refreshFeed(client)])
  const action = useMutation({
    mutationFn: () => api.follow(profile.id, !following),
    onSuccess: refresh,
    onError: (error) => {
      if (error instanceof UnknownMutationError) void refresh()
    },
  })
  return (
    <>
      <div className={s.hero}>
        <div className={s.pattern}>
          <span className="mark" />
        </div>
        <Avatar person={profile} size={106} />
        <h1>{profile.name}</h1>
        {me.id !== profile.id && (
          <button
            className="btn"
            aria-disabled={action.isPending}
            onClick={() => {
              if (!action.isPending) action.mutate()
            }}
          >
            {following ? 'Отписаться' : 'Подписаться'}
          </button>
        )}
      </div>
      {action.error && (
        <p role="alert" className="error">
          {message(action.error)}
        </p>
      )}
      <div className={s.lists}>
        <People title="Подписчики" people={profile.followers} />
        <People title="Подписки" people={profile.following} />
      </div>
    </>
  )
}

export function ProfilePage({ write }: { write: () => void }) {
  const { api, me } = useSession()
  const { id } = useParams()
  const valid = !!id && /^[1-9]\d*$/.test(id) && Number.isSafeInteger(Number(id))
  const profileId = Number(id) === me.id ? 'me' : Number(id)
  const query = useQuery({
    queryKey: ['profile', profileId],
    queryFn: ({ signal }) => api.profile(profileId, signal),
    enabled: valid,
  })
  const missing = !valid || (query.error instanceof ApiError && query.error.status === 404)
  return (
    <main className={s.profile}>
      <div className={s.top}>
        <Link to="/">
          <ArrowLeft />К ленте
        </Link>
        <button className="btn" onClick={write}>
          <Plus />
          Написать
        </button>
      </div>
      {missing ? (
        <Failure>Профиль не найден</Failure>
      ) : query.isError ? (
        <Failure retry={() => query.refetch()}>Не удалось загрузить профиль</Failure>
      ) : query.data ? (
        <Relations profile={query.data} key={query.data.id} />
      ) : (
        <Loading />
      )}
    </main>
  )
}
