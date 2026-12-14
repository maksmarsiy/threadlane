import { refreshFeed } from './queries'
import { useState } from 'react'
import { Ellipsis, Heart, Trash2 } from 'lucide-react'
import { Link } from 'react-router'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { message, UnknownMutationError, type Tweet } from '../api'
import { useSession } from '../session/Session'
import { Avatar, Dialog } from '../ui/Common'
import { Media } from './Media'
import s from './Feed.module.css'

const dateFormat = new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
})

function Delete({ id }: { id: number }) {
  const { api } = useSession()
  const client = useQueryClient()
  const [open, setOpen] = useState(false)
  const remove = useMutation({
    mutationFn: () => api.remove(id),
    onSuccess: () => refreshFeed(client),
    onError: (error) => {
      if (error instanceof UnknownMutationError) void refreshFeed(client)
    },
  })
  function close() {
    if (!remove.isPending) setOpen(false)
  }
  return (
    <>
      <button
        className={'icon ' + s.more}
        aria-label="Удалить публикацию"
        aria-haspopup="dialog"
        onClick={() => {
          remove.reset()
          setOpen(true)
        }}
      >
        <Ellipsis />
      </button>
      {open && (
        <Dialog compact title="Удалить публикацию?" onClose={close}>
          {remove.error && (
            <p role="alert" className="error">
              {message(remove.error)}
            </p>
          )}
          {remove.isSuccess && <p role="status">Запись удалена. Обновите ленту.</p>}
          <div className={s.confirm}>
            <button data-initial="" className="btn" disabled={remove.isPending} onClick={close}>
              Отмена
            </button>
            <button
              className="btn danger"
              disabled={
                remove.isPending || remove.isSuccess || remove.error instanceof UnknownMutationError
              }
              onClick={() => remove.mutate()}
            >
              <Trash2 />
              Удалить
            </button>
          </div>
        </Dialog>
      )}
    </>
  )
}

export function Post({ tweet }: { tweet: Tweet }) {
  const { api, me } = useSession()
  const client = useQueryClient()
  const { id, author, stamp, content, attachments, likes } = tweet
  const liked = likes.some((like) => like.user_id === me.id)
  const reaction = useMutation({
    mutationFn: () => api.like(id, !liked),
    onSuccess: () => refreshFeed(client),
    onError: (error) => {
      if (error instanceof UnknownMutationError) void refreshFeed(client)
    },
  })
  return (
    <article
      className={s.post}
      data-post={id}
      tabIndex={-1}
      aria-label={'Публикация · ' + author.name}
    >
      <div className={s.meta}>
        <Link to={'/profile/' + author.id}>
          <Avatar person={author} />
          <strong>{author.name}</strong>
        </Link>
        <time dateTime={stamp}>{dateFormat.format(new Date(stamp))}</time>
      </div>
      <div className={s.body}>
        <p dir="auto">{content}</p>
        {attachments.length > 0 && <Media id={id} urls={attachments} />}
        <button
          className={s.like}
          aria-label={'Лайки: ' + likes.length}
          aria-pressed={liked}
          aria-disabled={reaction.isPending}
          onClick={() => {
            if (!reaction.isPending) reaction.mutate()
          }}
        >
          <Heart />
          {likes.length}
        </button>
        {reaction.error && (
          <p className="error" role="alert">
            {message(reaction.error)}
          </p>
        )}
      </div>
      {author.id === me.id && <Delete id={id} />}
    </article>
  )
}
