import { refreshFeed } from '../feed/queries'
import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ApiError, message, UnknownMutationError } from '../api'
import { useSession } from '../session/Session'

export const maxLength = 4096
export const formats = ['image/jpeg', 'image/png', 'image/webp']
export const maxFiles = 4

export function validateText(text: string) {
  if (!text.trim()) return 'Введите текст публикации.'
  if (text.includes('\0')) return 'Удалите нулевой символ из текста.'
  if (Array.from(text).length > maxLength) return 'Сократите текст до 4096 символов.'
}
export function validateFile(file: File) {
  if (file.size > 5 * 1024 * 1024) return 'Файл превышает 5 МиБ.'
  if (!formats.includes(file.type)) return 'Выберите JPEG, PNG или WebP.'
}

type Attachment = {
  file: File
  preview?: string
  controller: AbortController
  id?: number
  error?: string
}

function dispose(item: Attachment) {
  item.controller.abort()
  if (item.preview) URL.revokeObjectURL(item.preview)
}

/** Черновик живёт до публикации или завершения сеанса, независимо от маршрута. */
export function useDraft(done: () => void) {
  const { api } = useSession()
  const client = useQueryClient()
  const [text, setText] = useState('')
  const [files, setFiles] = useState<Attachment[]>([])
  const [error, setError] = useState('')
  const [uncertain, setUncertain] = useState(false)
  const resources = useRef(new Map<AbortController, Attachment>())
  useEffect(() => {
    const current = resources.current
    return () => current.forEach(dispose)
  }, [])

  function start(file: File) {
    const error = validateFile(file)
    const item: Attachment = {
      file,
      error,
      controller: new AbortController(),
      preview: error ? undefined : URL.createObjectURL(file),
    }
    resources.current.set(item.controller, item)
    const { signal } = item.controller
    function finish(result: Partial<Attachment>) {
      if (!signal.aborted)
        setFiles((all) =>
          all.map((entry) =>
            entry.controller === item.controller ? { ...entry, ...result } : entry,
          ),
        )
    }
    if (!error)
      api.upload(file, signal).then(
        (id) => finish({ id }),
        (failure) => finish({ error: message(failure) }),
      )
    return item
  }

  function clear(item: Attachment) {
    dispose(item)
    resources.current.delete(item.controller)
  }

  function choose(selected: File[], index?: number) {
    setError('')
    if (index !== undefined) {
      const old = files[index]
      const replacement = selected[0]
      if (!old || !replacement) return
      clear(old)
      setFiles(files.with(index, start(replacement)))
    } else if (files.length + selected.length > maxFiles) {
      setError('Выберите не более четырёх изображений на публикацию.')
    } else {
      setFiles([...files, ...selected.map(start)])
    }
  }
  function remove(index: number) {
    const item = files[index]
    if (item) clear(item)
    setFiles(files.filter((_, i) => i !== index))
    setError('')
  }
  const publish = useMutation({
    mutationFn: async () => {
      const ids = files.flatMap((item) => (item.id ? [item.id] : []))
      if (ids.length !== files.length || validateText(text)) throw new Error()
      return api.publish(text, ids)
    },
    onError: (failure) => {
      if (failure instanceof UnknownMutationError) {
        setUncertain(true)
        void refreshFeed(client)
        return
      }
      if (failure instanceof ApiError && [403, 404, 409].includes(failure.status) && files.length) {
        setFiles((all) =>
          all.map((item) => ({ ...item, id: undefined, error: 'Загрузите файл повторно.' })),
        )
      }
      setError('Не удалось опубликовать. ' + message(failure))
    },
    onSuccess: () => {
      resources.current.forEach(dispose)
      resources.current.clear()
      setFiles([])
      setText('')
      setError('')
      setUncertain(false)
      void refreshFeed(client)
      done()
    },
  })
  return { text, setText, files, choose, remove, publish, error, setError, uncertain }
}
export type Draft = ReturnType<typeof useDraft>
