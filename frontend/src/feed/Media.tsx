import { feedKey } from './queries'
import { useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, ImageOff } from 'lucide-react'
import { useQueryClient, type InfiniteData } from '@tanstack/react-query'
import type { Tweet } from '../api'
import { Dialog } from '../ui/Common'
import s from './Media.module.css'

export function Media({ urls, id }: { urls: string[]; id: number }) {
  const client = useQueryClient()
  const [selected, setSelected] = useState<number | null>(null)
  const [failed, setFailed] = useState<Map<number, string>>(new Map())
  const tried = useRef(new Map<number, string>())
  const pending = useRef(new Set<number>())

  function currentUrl(index: number) {
    const data = client.getQueryData<InfiniteData<Tweet[]>>(feedKey)
    // Как и в Feed, при пересечении страниц берём последнюю версию записи.
    return data?.pages.flat().findLast((tweet) => tweet.id === id)?.attachments[index]
  }

  async function refreshLinks(index: number, url: string) {
    const query = client.getQueryCache().find({ queryKey: feedKey })
    // Иначе cancelRefetch: false присоединится к пагинации, не обновив прежние страницы.
    if (query?.state.fetchStatus === 'fetching' && query.state.fetchMeta?.fetchMore) {
      await query.promise?.catch(() => undefined)
      if (currentUrl(index) !== url) return
    }
    await client.invalidateQueries({ queryKey: feedKey }, { cancelRefetch: false })
  }

  // Повторная выдача может содержать тот же URL в пределах одной секунды.
  async function recover(index: number, url: string) {
    if (failed.get(index) === url) return
    if (tried.current.get(index) === url && pending.current.has(index)) return
    if (!tried.current.has(index)) {
      tried.current.set(index, url)
      // У каждого вложения свой URL; общий запрос ленты объединяет TanStack Query.
      pending.current.add(index)
      try {
        await refreshLinks(index, url)
      } finally {
        pending.current.delete(index)
      }
      if (currentUrl(index) !== url) return
    }
    setFailed((old) => new Map(old).set(index, url))
  }

  function picture(index: number, full = false) {
    const url = urls[index]
    if (!url?.startsWith('/media/') || failed.get(index) === url)
      return (
        <span className={s.unavailable}>
          <ImageOff />
          Изображение недоступно
        </span>
      )
    return (
      <img
        key={url}
        src={url}
        alt={full ? 'Вложение ' + (index + 1) : ''}
        onLoad={() => tried.current.delete(index)}
        onError={() => void recover(index, url)}
      />
    )
  }
  const count = urls.length
  function step(delta: number) {
    setSelected((current) => (current === null ? null : (current + delta + count) % count))
  }
  return (
    <>
      <div className={s.grid} data-count={count}>
        {urls.map((_, i) => (
          <button
            key={i}
            aria-label={`Открыть вложение ${i + 1} из ${count}`}
            onClick={() => setSelected(i)}
          >
            {picture(i)}
          </button>
        ))}
      </div>
      {selected !== null && (
        <Dialog
          title={`Изображение ${selected + 1} из ${count}`}
          onClose={() => setSelected(null)}
          onKeyDown={(event) => {
            if (event.key === 'ArrowRight') step(1)
            if (event.key === 'ArrowLeft') step(-1)
          }}
        >
          <div className={s.full}>{picture(selected, true)}</div>
          {count > 1 && (
            <div className={s.controls}>
              <button className="btn" onClick={() => step(-1)}>
                <ArrowLeft />
                Назад
              </button>
              <div>
                {urls.map((url, i) => (
                  <button
                    key={i}
                    aria-label={'Изображение ' + (i + 1)}
                    aria-pressed={i === selected}
                    onClick={() => setSelected(i)}
                  >
                    {failed.get(i) === url || !url.startsWith('/media/') ? (
                      i + 1
                    ) : (
                      <img src={url} alt="" />
                    )}
                  </button>
                ))}
              </div>
              <button className="btn" onClick={() => step(1)}>
                Далее
                <ArrowRight />
              </button>
            </div>
          )}
        </Dialog>
      )}
    </>
  )
}
