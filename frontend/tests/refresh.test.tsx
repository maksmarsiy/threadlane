import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { expect, it, vi } from 'vitest'
import { App } from '../src/App'
import type { Tweet } from '../src/api'

const me = { id: 1, name: 'Диана', followers: [], following: [] }
const first = '/api/tweets?offset=1&limit=5'
const second = '/api/tweets?offset=2&limit=5'
const ok = (fields: object) => Response.json({ result: true, ...fields })

function start(handle: (path: string) => Response | Promise<Response>) {
  const fetch = vi.fn(handle)
  vi.stubGlobal('fetch', fetch)
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  )
  return { user: userEvent.setup(), paths: () => fetch.mock.calls.map(([path]) => path) }
}

function post(id: number, attachments: string[] = []): Tweet {
  return {
    id,
    content: 'Запись ' + id,
    author: me,
    stamp: '2026-12-01T10:00:00Z',
    likes: [],
    attachments,
  }
}

const fresh = ['/media/new-1', '/media/new-2']

it.each([
  { scenario: 'нет повтора записи', duplicate: null, expected: [first, second, first, second] },
  { scenario: 'обновлены обе ссылки', duplicate: fresh, expected: [first, second] },
  {
    scenario: 'обновлена одна ссылка',
    duplicate: ['/media/new-1', '/media/old-2'],
    expected: [first, second, first, second],
  },
])(
  'при ошибках фото сохраняет вторую страницу и обновляет ссылки однократно: $scenario',
  async ({ duplicate, expected }) => {
    const delayed = Promise.withResolvers<Response>()
    let nextRequested = false
    const { user, paths } = start((path) => {
      if (path === '/api/users/me') return ok({ user: me })
      if (path === first) {
        const urls = nextRequested ? fresh : ['/media/old-1', '/media/old-2']
        return ok({ tweets: [post(1, urls), post(2), post(3), post(4), post(5)] })
      }
      if (path === second && !nextRequested) {
        nextRequested = true
        return delayed.promise
      }
      if (path === second) return ok({ tweets: [post(6)] })
      throw new Error('Лишний запрос: ' + path)
    })
    const previews = await screen.findAllByRole('button', { name: /Открыть вложение/ })
    await user.click(screen.getByText('Показать ещё'))
    expect(nextRequested).toBe(true)
    for (const preview of previews) fireEvent.error(preview.querySelector('img')!)
    expect(paths()).toEqual(['/api/users/me', first, second])

    const tweets = duplicate ? [post(1, duplicate), post(6)] : [post(6)]
    await act(async () => delayed.resolve(ok({ tweets })))
    await waitFor(() => {
      expect(previews.map((preview) => preview.querySelector('img')?.getAttribute('src'))).toEqual(
        fresh,
      )
    })
    expect(screen.getAllByRole('article')).toHaveLength(6)
    expect(screen.getByText('Запись 6')).toBeVisible()
    expect(paths()).toEqual(['/api/users/me', ...expected])

    fireEvent.error(previews[0]!.querySelector('img')!)
    expect(await screen.findByText('Изображение недоступно')).toBeVisible()
    expect(paths()).toEqual(['/api/users/me', ...expected])
  },
)

it('при открытии своего профиля перечитывает подписчиков после изменения в другом сеансе', async () => {
  let subscribed = false
  const { user, paths } = start((path) => {
    if (path === first) return ok({ tweets: [] })
    if (path !== '/api/users/me') throw new Error('Лишний запрос: ' + path)
    const followers = subscribed ? [{ id: 2, name: 'Максим' }] : []
    return ok({ user: { ...me, followers } })
  })

  await screen.findByText('Пока нет публикаций')
  subscribed = true
  await user.click(screen.getByText('Мой профиль'))
  expect(await screen.findByRole('link', { name: 'Максим' })).toBeVisible()
  expect(paths()).toEqual(['/api/users/me', first, '/api/users/me'])
})
