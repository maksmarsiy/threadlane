import { feedKey } from './queries'
import { memo, useLayoutEffect, useRef } from 'react'
import { useInfiniteQuery } from '@tanstack/react-query'
import { useSession } from '../session/Session'
import { Loading, Failure } from '../ui/Common'
import { Post } from './Post'
import s from './Feed.module.css'

const limit = 5

/** При смене ранга сохраняем элемент по ID, при удалении — соседнюю запись. */
function usePostFocus(ids: number[]) {
  const previous = useRef<{ id: number; position: number; target: HTMLElement } | null>(null)
  useLayoutEffect(() => {
    const saved = previous.current
    if (!saved) return
    const position = ids.indexOf(saved.id)
    if (position < 0) {
      previous.current = null
      if (document.activeElement !== document.body) return
      const next = ids[Math.min(saved.position, ids.length - 1)]
      document.querySelector<HTMLElement>(next ? `[data-post="${next}"]` : '#feed-title')?.focus()
    } else if (position !== saved.position && saved.target.isConnected) {
      saved.position = position
      if (document.activeElement === document.body) saved.target.focus({ preventScroll: true })
      if (document.activeElement === saved.target) saved.target.scrollIntoView({ block: 'nearest' })
    }
  }, [ids])
  return (target: HTMLElement) => {
    const id = Number(target.closest('article')?.dataset.post)
    previous.current = id ? { id, position: ids.indexOf(id), target } : null
  }
}

export const Feed = memo(function Feed() {
  const { api } = useSession()
  const feed = useInfiniteQuery({
    queryKey: feedKey,
    initialPageParam: 1,
    queryFn: ({ signal, pageParam }) => api.feed(pageParam, limit, signal),
    getNextPageParam: (last, pages) => (last.length === limit ? pages.length + 1 : undefined),
  })
  const posts = new Map(feed.data?.pages.flat().map((tweet) => [tweet.id, tweet]))
  const remember = usePostFocus([...posts.keys()])
  if (feed.isPending) return <Loading />
  return (
    <section
      onFocusCapture={(event) => remember(event.target)}
      aria-label="Публикации"
      aria-busy={feed.isFetching}
    >
      {feed.isError && (
        <Failure retry={() => (feed.isFetchNextPageError ? feed.fetchNextPage() : feed.refetch())}>
          Не удалось загрузить ленту
        </Failure>
      )}
      {!feed.isError && !posts.size && (
        <div className={s.empty}>
          <h2>Пока нет публикаций</h2>
          <p>Здесь появятся ваши записи и публикации тех, на кого вы подписаны.</p>
        </div>
      )}
      {[...posts.values()].map((tweet) => (
        <Post tweet={tweet} key={tweet.id} />
      ))}
      {feed.hasNextPage && !feed.isError && (
        <button
          className={'btn ' + s.load}
          disabled={feed.isFetching}
          onClick={() => feed.fetchNextPage()}
        >
          {feed.isFetchingNextPage ? 'Загрузка…' : 'Показать ещё'}
        </button>
      )}
    </section>
  )
})
