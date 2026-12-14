import type { QueryClient } from '@tanstack/react-query'

export const feedKey = ['feed'] as const

/** Первая загрузка без данных в кэше сама не отменяется при invalidateQueries. */
export async function refreshFeed(client: QueryClient) {
  const filter = { queryKey: feedKey }
  await client.cancelQueries(filter)
  client.removeQueries({ ...filter, type: 'inactive' })
  await client.invalidateQueries(filter)
}
