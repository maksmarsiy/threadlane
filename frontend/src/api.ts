export type Person = { id: number; name: string }
export type Profile = Person & { followers: Person[]; following: Person[] }
export type Tweet = {
  id: number
  content: string
  stamp: string
  author: Person
  attachments: string[]
  likes: { user_id: number; name: string }[]
}

export class ApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export class UnknownMutationError extends Error {
  constructor(cause: unknown) {
    super('Сервер не подтвердил результат. Действие могло выполниться.', { cause })
  }
}

export const writeTimeoutMs = 15_000

/** При смене сеанса чтения отменяются, а для уже отправленных мутаций ждём ответа или тайм-аута. */
export function createApi(key: string, expired: () => void) {
  const session = new AbortController()
  const writes = new Set<Promise<unknown>>()
  async function request<T>(
    path: string,
    method = 'GET',
    body?: FormData | string,
    signal?: AbortSignal,
    writing = false,
  ): Promise<T> {
    session.signal.throwIfAborted()
    const combined = writing
      ? signal
      : AbortSignal.any(signal ? [session.signal, signal] : [session.signal])
    const headers = new Headers({ 'api-key': key })
    if (typeof body === 'string') headers.set('Content-Type', 'application/json')
    const response = await fetch('/api/' + path, {
      headers,
      method,
      body,
      signal: combined,
      cache: 'no-store',
      redirect: 'error',
    })
    session.signal.throwIfAborted()
    combined?.throwIfAborted()
    if (response.status === 401) expired()
    const data = (await response.json()) as T & { result: boolean; error_message?: string }
    session.signal.throwIfAborted()
    combined?.throwIfAborted()
    if (!response.ok || data.result !== true) {
      // Только явный клиентский отказ по контракту считается подтверждённым.
      if (writing && !(response.status >= 400 && response.status < 500 && data.result === false))
        throw new Error('Нет подтверждения результата записи')
      throw new ApiError(response.status, data.error_message || 'Ошибка сервера.')
    }
    return data
  }

  function write<T>(path: string, method: 'POST' | 'DELETE', body?: string) {
    // Отмена fetch не откатывает транзакцию, уже начатую на сервере.
    const deadline = new AbortController()
    const timer = setTimeout(() => deadline.abort(), writeTimeoutMs)
    const response = request<T>(path, method, body, deadline.signal, true)
      .catch((error: unknown) => {
        session.signal.throwIfAborted()
        if (error instanceof ApiError) throw error
        throw new UnknownMutationError(error)
      })
      .finally(() => clearTimeout(timer))
    writes.add(response)
    const remove = () => writes.delete(response)
    void response.then(remove, remove)
    return response
  }

  return {
    close: () => {
      session.abort()
      return Promise.allSettled(writes)
    },
    profile: async (id: number | 'me', signal: AbortSignal) =>
      (await request<{ user: Profile }>('users/' + id, 'GET', undefined, signal)).user,
    feed: async (page: number, limit: number, signal: AbortSignal) =>
      (
        await request<{ tweets: Tweet[] }>(
          `tweets?offset=${page}&limit=${limit}`,
          'GET',
          undefined,
          signal,
        )
      ).tweets,
    upload: async (file: File, signal: AbortSignal) => {
      const body = new FormData()
      body.append('file', file)
      return (await request<{ media_id: number }>('medias', 'POST', body, signal)).media_id
    },
    publish: (text: string, ids: number[]) =>
      write<{ tweet_id: number }>(
        'tweets',
        'POST',
        JSON.stringify({ tweet_data: text, tweet_media_ids: ids }),
      ),
    remove: (id: number) => write(`tweets/${id}`, 'DELETE'),
    like: (id: number, add: boolean) => write(`tweets/${id}/likes`, add ? 'POST' : 'DELETE'),
    follow: (id: number, add: boolean) => write(`users/${id}/follow`, add ? 'POST' : 'DELETE'),
  }
}
export type Api = ReturnType<typeof createApi>
export function message(error: unknown) {
  if (error instanceof UnknownMutationError) return error.message + ' Проверьте актуальные данные.'
  return error instanceof ApiError
    ? error.message
    : 'Не удалось получить ответ сервера. Проверьте соединение и повторите попытку.'
}
