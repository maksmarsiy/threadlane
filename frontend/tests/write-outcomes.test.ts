import { expect, it, vi } from 'vitest'
import { ApiError, createApi, UnknownMutationError, writeTimeoutMs } from '../src/api'

it('ограничивает ожидание записи и смены сеанса, не повторяя мутацию', async () => {
  vi.useFakeTimers()
  try {
    const fetch = vi.fn(
      (_url: string, { signal }: RequestInit) =>
        new Promise<Response>((_, reject) => {
          signal?.addEventListener('abort', () => reject(signal.reason), { once: true })
        }),
    )
    vi.stubGlobal('fetch', fetch)

    const writer = createApi('test', () => {})
    const outcome = writer.remove(1).catch((error: unknown) => error)
    await vi.advanceTimersByTimeAsync(writeTimeoutMs)
    expect(await outcome).toBeInstanceOf(UnknownMutationError)
    expect(fetch).toHaveBeenCalledTimes(1)

    const switching = createApi('test', () => {})
    void switching.like(1, true).catch(() => {})
    let switched = false
    const closing = switching.close().then(() => {
      switched = true
    })
    await vi.advanceTimersByTimeAsync(writeTimeoutMs - 1)
    expect(switched).toBe(false)
    expect(fetch.mock.calls.at(-1)?.[1].signal?.aborted).toBe(false)
    await vi.advanceTimersByTimeAsync(1)
    await closing
    expect(switched).toBe(true)
    expect(fetch).toHaveBeenCalledTimes(2)
  } finally {
    vi.useRealTimers()
  }
})

it('отличает подтверждённый отказ API от ошибки 5xx и некорректного ответа', async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({ result: false, error_message: 'Нет прав' }, { status: 403 }),
    )
    .mockResolvedValueOnce(
      Response.json({ result: false, error_message: 'Ошибка сервера' }, { status: 500 }),
    )
    .mockResolvedValueOnce(new Response('instead of JSON', { status: 200 }))
  vi.stubGlobal('fetch', fetch)
  const api = createApi('test', () => {})
  await expect(api.remove(1)).rejects.toBeInstanceOf(ApiError)
  await expect(api.remove(1)).rejects.toBeInstanceOf(UnknownMutationError)
  await expect(api.remove(1)).rejects.toBeInstanceOf(UnknownMutationError)
  expect(fetch).toHaveBeenCalledTimes(3)
})
