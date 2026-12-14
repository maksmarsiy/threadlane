import { useId, useRef } from 'react'
import { Check, Image, LoaderCircle, X } from 'lucide-react'
import { useSession } from '../session/Session'
import { Avatar } from '../ui/Common'
import { formats, maxLength, maxFiles, validateFile, validateText, type Draft } from './useDraft'
import s from './Composer.module.css'

export function Composer({ draft, expand }: { draft: Draft; expand?: () => void }) {
  const { me } = useSession()
  const { text, files, error, setError, publish, uncertain } = draft
  const textarea = useRef<HTMLTextAreaElement>(null)
  const picker = useRef<HTMLInputElement>(null)
  const replace = useRef<number | undefined>(undefined)
  const add = useRef<HTMLButtonElement>(null)
  const errors = useRef<HTMLParagraphElement>(null)
  const hint = useId()
  const length = Array.from(text).length
  const busy = publish.isPending
  const loading = files.some((file) => !file.id && !file.error)

  function pick(index?: number) {
    replace.current = index
    if (picker.current) {
      picker.current.multiple = index === undefined
      picker.current.click()
    }
  }
  function submit() {
    if (busy || loading) return
    const invalid = validateText(text)
    if (invalid) {
      setError(invalid)
      textarea.current?.focus()
    } else if (files.some((item) => !item.id)) {
      setError('Проверьте вложения перед отправкой.')
      errors.current?.focus()
    } else {
      setError('')
      publish.mutate()
    }
  }

  return (
    <form
      className={expand ? s.inline : s.modal}
      onSubmit={(event) => {
        event.preventDefault()
        submit()
      }}
    >
      {expand ? (
        <div className={s.caption}>
          <strong>Написать в ленту</strong>
          <button type="button" onClick={expand}>
            Открыть редактор
          </button>
        </div>
      ) : (
        <strong className={s.person}>
          <Avatar person={me} size={34} />
          {me.name}
        </strong>
      )}
      <div className={s.field}>
        <textarea
          data-initial=""
          ref={textarea}
          aria-label="Текст публикации"
          aria-describedby={hint}
          aria-invalid={Boolean(error && validateText(text))}
          rows={expand ? 1 : 4}
          readOnly={busy}
          placeholder="Чем хотите поделиться?"
          value={text}
          onChange={(event) => {
            draft.setText(event.target.value)
            setError('')
          }}
        />
        {(!expand || text) && (
          <span className={length > maxLength ? 'error' : undefined}>
            {length} / {maxLength}
          </span>
        )}
      </div>
      <Attachments draft={draft} pick={pick} afterRemove={() => add.current?.focus()} />
      <p id={hint} className="error" tabIndex={-1} ref={errors} role="alert">
        {error ||
          (uncertain
            ? 'Сервер не подтвердил публикацию. Черновик сохранён. Проверьте ленту перед повтором: запись могла быть добавлена.'
            : '')}
      </p>
      <div className={s.actions}>
        <input
          hidden
          multiple
          ref={picker}
          type="file"
          accept={formats.join(',')}
          onChange={(event) => {
            const selected = Array.from(event.target.files ?? [])
            if (selected.length) draft.choose(selected, replace.current)
            event.target.value = ''
          }}
        />
        <button
          ref={add}
          type="button"
          className={expand ? s.add : 'btn'}
          disabled={busy || files.length >= maxFiles}
          onClick={() => pick()}
          aria-label="Добавить фото"
        >
          <Image />
          {expand ? (
            <>
              <span>Изображение</span>
              <span>Фото</span>
            </>
          ) : (
            'Добавить фото'
          )}
        </button>
        <button
          className={text.trim() && !loading ? 'btn primary' : 'btn'}
          disabled={busy || loading}
        >
          {busy ? 'Публикуем…' : uncertain ? 'Всё равно опубликовать' : 'Опубликовать'}
        </button>
      </div>
    </form>
  )
}

function Attachments({
  draft,
  pick,
  afterRemove,
}: {
  draft: Draft
  pick: (index: number) => void
  afterRemove: () => void
}) {
  const { files, publish } = draft
  const busy = publish.isPending
  if (!files.length) return null
  return (
    <div className={s.attachments}>
      {files.map(({ file, id, error: issue, preview }, index) => (
        <div className={s.item} key={index}>
          <div className={s.preview}>
            {preview ? <img src={preview} alt={file.name} /> : <Image />}
            <button
              type="button"
              className="icon"
              aria-label={'Убрать вложение ' + (index + 1)}
              disabled={busy}
              onClick={() => {
                draft.remove(index)
                requestAnimationFrame(afterRemove)
              }}
            >
              <X />
            </button>
          </div>
          <div role="status">
            {issue ? (
              <>
                <span className="error">{issue}</span>
                {!validateFile(file) && (
                  <button type="button" onClick={() => draft.choose([file], index)}>
                    Повторить
                  </button>
                )}
                <button type="button" onClick={() => pick(index)}>
                  Заменить файл
                </button>
              </>
            ) : id ? (
              <span className={s.ready}>
                <Check />
                Загружено
              </span>
            ) : (
              <span>
                <LoaderCircle />
                Загрузка…
              </span>
            )}
          </div>
        </div>
      ))}
      <span>
        {files.length} из {maxFiles} изображений
      </span>
    </div>
  )
}
