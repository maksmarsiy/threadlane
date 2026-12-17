import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { expect, it, vi } from 'vitest'
import { App } from '../src/App'
import type { Tweet } from '../src/api'

const diana = { id: 1, name: 'Диана' }
const maksim = { id: 2, name: 'Максим' }
const me = { ...diana, followers: [], following: [maksim] }
const post: Tweet = {
  id: 1,
  content: 'Новая запись',
  stamp: '2026-12-01T10:00:00Z',
  author: diana,
  likes: [],
  attachments: [],
}
const ok = (fields: object = {}) => Response.json({ result: true, ...fields })
const fail = (status: number) =>
  Response.json({ result: false, error_message: 'Ошибка ' + status }, { status })
const feed = '/api/tweets?offset=1&limit=5'
const button = (name: string) => screen.getByRole('button', { name })
const file = (name: string) => new File(['data'], name, { type: 'image/png' })

function start(
  handle: (path: string, init: RequestInit) => Response | Promise<Response>,
  path = '/',
) {
  const mock = vi.fn(async (url: string, init: RequestInit) => {
    expect(new Headers(init.headers).has('api-key')).toBe(true)
    return handle(url, init)
  })
  vi.stubGlobal('fetch', mock)
  const view = render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
  return { user: userEvent.setup(), mock, unmount: view.unmount }
}
function withFeed(
  tweets: Tweet[],
  other: (path: string, init: RequestInit) => Response | Promise<Response> = () => fail(404),
) {
  return start((path, init) => {
    if (path === '/api/users/me') return ok({ user: me })
    if (path === feed) return ok({ tweets })
    return other(path, init)
  })
}

it('сохраняет прямой маршрут до идентификации и определяет подписку по followers', async () => {
  let following = true
  const { user } = start((path, init) => {
    if (path.endsWith('/me')) return ok({ user: me })
    if (path === '/api/users/2/follow') {
      following = init.method !== 'DELETE'
      return ok()
    }
    if (path === '/api/users/2')
      return ok({ user: { ...maksim, followers: following ? [diana] : [], following: [] } })
    return fail(404)
  }, '/profile/2')
  await user.click(await screen.findByText('Отписаться'))
  expect(await screen.findByText('Подписаться')).toBeInTheDocument()
  await user.click(screen.getByText('Мой профиль'))
  expect(await screen.findByRole('heading', { name: 'Диана' })).toBeVisible()
  expect(screen.queryByText('Подписаться')).toBeNull()
})

it('предлагает повторный выбор при 401 и не продолжает загрузку ленты', async () => {
  let first = true
  const { mock, user } = start((path) => {
    if (first) {
      first = false
      return fail(401)
    }
    return path.endsWith('/me') ? ok({ user: me }) : ok({ tweets: [] })
  })
  await screen.findByText(/Ключ недействителен/)
  expect(mock).toHaveBeenCalledTimes(1)
  await user.click(button('Диана'))
  expect(await screen.findByText('Пока нет публикаций')).toBeVisible()
})

it('изолирует черновик, кэш и отложенные ответы при смене пользователя', async () => {
  const slow = Promise.withResolvers<Response>()
  let current = 0
  const { user, mock } = start((path) => {
    if (path.endsWith('/me')) return ok({ user: ++current === 1 ? me : { ...me, ...maksim } })
    return current === 1 ? slow.promise : ok({ tweets: [] })
  })
  const editor = await screen.findByRole('textbox')
  await user.type(editor, 'Черновик')
  await user.click(button('Демо: Диана'))
  await user.click(button('Максим'))
  await screen.findByText('Пока нет публикаций')
  expect(mock.mock.calls.find(([url]) => url === feed)?.[1].signal?.aborted).toBe(true)
  await act(async () => slow.resolve(ok({ tweets: [post] })))
  expect(screen.queryByText(post.content)).toBeNull()
  expect(screen.getByRole('textbox')).toHaveValue('')
})

it('различает ошибку, повторную загрузку и пустой ответ', async () => {
  let reads = 0
  const { user } = start((path) =>
    path.endsWith('/me') ? ok({ user: me }) : reads++ ? ok({ tweets: [] }) : fail(500),
  )
  await screen.findByText('Не удалось загрузить ленту')
  await user.click(button('Повторить'))
  await screen.findByText('Пока нет публикаций')
})

it('запрашивает страницы с единицы, сохраняет порядок и убирает дубликаты', async () => {
  const tweets = [4, 5, 3, 1, 2].map((id) => ({ ...post, id, content: String(id) }))
  const { user } = withFeed(tweets, (path) =>
    path === '/api/tweets?offset=2&limit=5'
      ? ok({ tweets: [tweets[4], { ...post, id: 6, content: '6' }] })
      : fail(400),
  )
  await user.click(await screen.findByText('Показать ещё'))
  await screen.findByText('6')
  expect(screen.getAllByRole('article').map((el) => el.querySelector('p')?.textContent)).toEqual([
    '4',
    '5',
    '3',
    '1',
    '2',
    '6',
  ])
  expect(screen.queryByText('Показать ещё')).toBeNull()
})

it.each([403, 404])('предлагает удаление только автору и показывает ошибку %i', async (status) => {
  const { user } = withFeed([post, { ...post, id: 2, author: maksim }], () => fail(status))
  await screen.findAllByRole('article')
  await user.click(button('Удалить публикацию'))
  expect(button('Отмена')).toHaveFocus()
  await user.click(button('Удалить'))
  await screen.findByText('Ошибка ' + status)
  expect(screen.getAllByRole('article')).toHaveLength(2)
})

it('передаёт ID по порядку выбора при обратном порядке завершения загрузки', async () => {
  const slow = Promise.withResolvers<Response>()
  let body: unknown
  const { user } = withFeed([], (path, init) => {
    if (path === '/api/medias') {
      const item = (init.body as FormData).get('file') as File
      return item.name === '1' ? slow.promise : ok({ media_id: 9 })
    }
    body = JSON.parse(String(init.body))
    return ok({ tweet_id: 3 })
  })
  await user.type(await screen.findByRole('textbox'), 'Текст')
  await user.click(button('Открыть редактор'))
  const dialog = within(screen.getByRole('dialog'))
  expect(dialog.getByRole('textbox')).toHaveValue('Текст')
  const input = screen.getByRole('dialog').querySelector('input')!
  await user.click(dialog.getByRole('button', { name: 'Добавить фото' }))
  await user.upload(input, [file('1'), file('2')])
  await dialog.findByText('Загружено')
  expect(dialog.getByText('Опубликовать')).toBeDisabled()
  slow.resolve(ok({ media_id: 15 }))
  await waitFor(() => expect(dialog.getByText('Опубликовать')).toBeEnabled())
  await user.click(dialog.getByText('Опубликовать'))
  await waitFor(() => expect(body).toEqual({ tweet_data: 'Текст', tweet_media_ids: [15, 9] }))
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  expect(screen.getByRole('textbox')).toHaveValue('')
})

it('сохраняет текст при отказе загрузки и конфликте привязки', async () => {
  let uploads = 0
  let posts = 0
  const { user } = withFeed([], (path) => {
    if (path.endsWith('medias')) return uploads++ ? ok({ media_id: 7 }) : fail(415)
    posts++
    return fail(409)
  })
  await user.type(await screen.findByRole('textbox'), 'Текст')
  await user.upload(document.querySelector('input')!, file('1'))
  await screen.findByText('Ошибка 415')
  await user.click(button('Опубликовать'))
  expect(posts).toBe(0)
  await user.click(button('Повторить'))
  await screen.findByText('Загружено')
  await user.click(button('Опубликовать'))
  await screen.findByText(/Ошибка 409/)
  expect(screen.getByRole('textbox')).toHaveValue('Текст')
  expect(button('Повторить')).toBeEnabled()
})

it('обновляет недоступную ссылку один раз', async () => {
  const { mock } = withFeed([{ ...post, attachments: ['/media/example'] }])
  const open = await screen.findByRole('button', { name: 'Открыть вложение 1 из 1' })
  fireEvent.error(open.querySelector('img')!)
  await screen.findByText('Изображение недоступно')
  expect(mock.mock.calls.filter(([url]) => url === feed)).toHaveLength(2)
})

it('перечитывает ранжирование после лайка и оставляет фокус на записи', async () => {
  let liked = false
  const other = { ...post, id: 2, author: maksim, content: 'Другая запись' }
  const { user } = start((path, init) => {
    if (path.endsWith('/me')) return ok({ user: me })
    if (path === '/api/tweets/2/likes') {
      liked = init.method === 'POST'
      return ok()
    }
    return ok({
      tweets: liked
        ? [{ ...other, likes: [{ user_id: diana.id, name: diana.name }] }, post]
        : [post, other],
    })
  })
  await screen.findByText(other.content)
  await user.click(screen.getAllByRole('button', { name: 'Лайки: 0' })[1]!)
  const reaction = await screen.findByRole('button', { name: 'Лайки: 1', pressed: true })
  expect(reaction).toHaveFocus()
  expect(screen.getAllByRole('article')[0]).toHaveTextContent(other.content)
  await user.click(reaction)
  await waitFor(() => expect(screen.getAllByRole('article')[0]).toHaveTextContent(post.content))
})

it('после удаления единственной записи переводит фокус на заголовок', async () => {
  let removed = false
  const { user } = start((path, init) => {
    if (path.endsWith('/me')) return ok({ user: me })
    if (init.method === 'DELETE') {
      removed = true
      return ok()
    }
    return ok({ tweets: removed ? [] : [post] })
  })
  await user.click(await screen.findByRole('button', { name: 'Удалить публикацию' }))
  await user.click(button('Удалить'))
  await screen.findByText('Пока нет публикаций')
  expect(screen.getByRole('heading', { name: 'Лента' })).toHaveFocus()
})

it('не отправляет лишние файлы и возвращает фокус к добавлению после снятия вложения', async () => {
  const { user, mock } = withFeed([], () => ok({ media_id: 1 }))
  await screen.findByRole('textbox')
  const input = document.querySelector('input')!
  await user.upload(input, ['1', '2', '3', '4', '5'].map(file))
  expect(await screen.findByText(/не более четырёх/)).toBeVisible()
  expect(mock.mock.calls.filter(([url]) => url.endsWith('medias'))).toHaveLength(0)
  await user.upload(input, file('1'))
  await screen.findByText('Загружено')
  await user.click(button('Убрать вложение 1'))
  await waitFor(() => expect(button('Добавить фото')).toHaveFocus())
  expect(URL.revokeObjectURL).toHaveBeenCalled()
})

it('не запрашивает ленту при ручном выборе темы', async () => {
  const { user, mock } = withFeed([])
  await screen.findByText('Пока нет публикаций')
  const initial = mock.mock.calls.length
  await user.click(button('Тёмная тема'))
  expect(localStorage.getItem('theme')).toBe(document.documentElement.dataset.theme)
  expect(mock).toHaveBeenCalledTimes(initial)
})

it('перечитывает ленту даже при отправке до окончания первой загрузки', async () => {
  const initial = Promise.withResolvers<Response>()
  let published = false
  const { user } = start((path, init) => {
    if (path.endsWith('/me')) return ok({ user: me })
    if (init.method === 'POST') {
      published = true
      return ok({ tweet_id: post.id })
    }
    return published ? ok({ tweets: [post] }) : initial.promise
  })
  await user.type(await screen.findByRole('textbox'), post.content)
  await user.click(button('Опубликовать'))
  await waitFor(() => expect(screen.getByRole('textbox')).toHaveValue(''))
  initial.resolve(ok({ tweets: [] }))
  await screen.findByText(post.content)
})

it('перезагружает актуальную ленту трёх пользователей и ждёт уже отправленный лайк', async () => {
  const people = [diana, maksim, { id: 3, name: 'Оксана' }]
  const credentials = ['demo-diana', 'demo-maxim', 'demo-oksana']
  const pendingWrite = Promise.withResolvers<void>()
  const writeStarted = Promise.withResolvers<void>()
  const likes = new Set<number>()
  const methods: string[] = []
  const { user, mock } = start(async (path, init) => {
    const index = credentials.indexOf(new Headers(init.headers).get('api-key') ?? '')
    const person = people[index]!
    if (path.endsWith('/me')) return ok({ user: { ...me, ...person } })
    if (path.endsWith('/likes')) {
      methods.push(init.method + ' ' + person.name)
      if (person === diana) {
        writeStarted.resolve()
        await pendingWrite.promise
      }
      if (init.method === 'POST') likes.add(person.id)
      else likes.delete(person.id)
      return ok()
    }
    const authors = people.filter((candidate) => likes.has(candidate.id))
    return ok({
      tweets: [
        {
          ...post,
          attachments: ['/media/example-' + person.id],
          likes: authors.map(({ id, name }) => ({ user_id: id, name })),
        },
        { ...post, id: person.id + 10, content: 'Лента ' + person.name, author: person },
      ],
    })
  })
  async function pick(from: string, to: string) {
    await user.click(button('Демо: ' + from))
    await user.click(button(to))
  }
  async function heart(count: number, pressed: boolean) {
    const row = (await screen.findByText(post.content)).closest('article')!
    return within(row).findByRole('button', { name: 'Лайки: ' + count, pressed })
  }

  await user.click(await heart(0, false))
  await writeStarted.promise
  const writeSignal = mock.mock.calls.find(([url]) => url.endsWith('/likes'))?.[1].signal
  await pick('Диана', 'Максим')
  expect(screen.queryByText(post.content)).toBeNull()
  expect(writeSignal?.aborted).not.toBe(true)
  expect(mock.mock.calls.filter(([url]) => url.endsWith('/me'))).toHaveLength(1)
  await act(async () => pendingWrite.resolve())

  await screen.findByText('Лента Максим')
  await user.click(await heart(1, false))
  await heart(2, true)
  await pick('Максим', 'Оксана')
  await screen.findByText('Лента Оксана')
  await user.click(await heart(2, false))
  await heart(3, true)
  await pick('Оксана', 'Диана')
  await screen.findByText('Лента Диана')
  await heart(3, true)
  expect(screen.queryByText('Лента Оксана')).toBeNull()
  const image = button('Открыть вложение 1 из 1').querySelector('img')
  expect(image).toHaveAttribute('src', '/media/example-1')
  expect(methods).toEqual(['POST Диана', 'POST Максим', 'POST Оксана'])
  const reads = mock.mock.calls.filter(([url]) => url.endsWith('/me') || url === feed)
  const usedKeys = reads
    .filter(([url]) => url.endsWith('/me'))
    .map(([, init]) => new Headers(init.headers).get('api-key'))
  expect(usedKeys).toEqual([...credentials, credentials[0]])
  expect(reads.every(([, init]) => init.cache === 'no-store')).toBe(true)
  expect(mock.mock.calls.some(([url]) => url === '/api/medias')).toBe(false)
})

it('показывает новую ссылку после ошибки прежней без повторной загрузки файла', async () => {
  let link = '/media/old'
  const { user, mock } = start((path) => {
    if (path.endsWith('/me')) return ok({ user: me })
    if (path === feed) return ok({ tweets: [{ ...post, attachments: [link] }] })
    return ok()
  })
  const thumbnail = await screen.findByRole('button', { name: 'Открыть вложение 1 из 1' })
  fireEvent.error(thumbnail.querySelector('img')!)
  await within(thumbnail).findByText('Изображение недоступно')
  link = '/media/fresh'
  await user.click(button('Лайки: 0'))
  await waitFor(() => expect(thumbnail.querySelector('img')).toHaveAttribute('src', link))
  expect(mock.mock.calls.some(([url]) => url === '/api/medias')).toBe(false)
})

it('восстанавливает демопрофиль по ID и запрашивает его ленту после перезагрузки', async () => {
  const handle = (path: string, init: RequestInit) => {
    const isMaksim = new Headers(init.headers).get('api-key') === 'demo-maxim'
    const person = isMaksim ? maksim : diana
    if (path.endsWith('/me')) return ok({ user: { ...me, ...person } })
    return ok({
      tweets: [
        {
          ...post,
          content: 'Лента ' + person.name,
          author: person,
          likes: [{ user_id: diana.id, name: diana.name }],
        },
      ],
    })
  }
  const { user, unmount } = start(handle)
  await screen.findByText('Лента Диана')
  await user.click(button('Демо: Диана'))
  await user.click(button('Максим'))
  await screen.findByText('Лента Максим')
  expect(Object.entries(sessionStorage)).toEqual([['threadlane.demo-user-id', '2']])
  unmount()

  const { mock } = start(handle)
  await screen.findByText('Лента Максим')
  expect(screen.queryByText('Лента Диана')).toBeNull()
  expect(screen.getByRole('button', { name: 'Лайки: 1', pressed: false })).toBeVisible()
  expect(
    mock.mock.calls.map(([path, init]) => [path, new Headers(init.headers).get('api-key')]),
  ).toEqual([
    ['/api/users/me', 'demo-maxim'],
    [feed, 'demo-maxim'],
  ])
})

it('использует демопрофиль по умолчанию при неизвестном сохранённом ID', async () => {
  sessionStorage.setItem('threadlane.demo-user-id', '9999')
  const { mock } = withFeed([])
  await screen.findByText('Пока нет публикаций')
  expect(new Headers(mock.mock.calls[0]?.[1].headers).get('api-key')).toBe('demo-diana')
})

it('сохраняет черновик и предлагает проверить ленту, если ответ на публикацию потерян', async () => {
  let published = false
  let attempts = 0
  const { user } = start((path, init) => {
    if (path.endsWith('/me')) return ok({ user: me })
    if (path === feed) return ok({ tweets: published ? [post] : [] })
    if (path === '/api/tweets' && init.method === 'POST') {
      attempts++
      published = true
      return Promise.reject(new TypeError('Network connection lost'))
    }
    return fail(404)
  })
  const editor = await screen.findByRole('textbox')
  await user.type(editor, post.content)
  await user.click(button('Опубликовать'))

  expect(await screen.findByText(/Сервер не подтвердил публикацию/)).toBeVisible()
  expect(await screen.findByText(post.content, { selector: 'article p' })).toBeVisible()
  expect(editor).toHaveValue(post.content)
  expect(attempts).toBe(1)
  await user.type(editor, '!')
  expect(screen.getByText(/Проверьте ленту перед повтором/)).toBeVisible()
  expect(button('Всё равно опубликовать')).toBeEnabled()
})

it('сверяет состояние ленты после неопределённого результата удаления', async () => {
  let deleted = false
  let attempts = 0
  const { user } = start((path, init) => {
    if (path.endsWith('/me')) return ok({ user: me })
    if (path === feed) return ok({ tweets: deleted ? [] : [post] })
    if (path === '/api/tweets/1' && init.method === 'DELETE') {
      deleted = true
      attempts++
      return Promise.resolve(new Response('Bad Gateway', { status: 502 }))
    }
    return fail(404)
  })

  await user.click(await screen.findByRole('button', { name: 'Удалить публикацию' }))
  await user.click(button('Удалить'))
  expect(await screen.findByText('Пока нет публикаций')).toBeVisible()
  expect(attempts).toBe(1)
})
