import { expect, it } from 'vitest'
import { validateFile, validateText } from '../src/composer/useDraft'

it('считает кодовые точки, включая переносы', () => {
  const full = '🌿'.repeat(4095) + '\n'
  expect(validateText(full)).toBeUndefined()
  expect(validateText(full + ' ')).toBeTruthy()
})
it.each(['', ' \t\n', 'до\0после'])('отклоняет недопустимый текст %j', (text) => {
  expect(validateText(text)).toBeTruthy()
})
it.each(['image/png', 'image/jpeg', 'image/webp'])('принимает %s до 5 МиБ', (type) => {
  const bytes = new Uint8Array(5 * 1024 * 1024)
  expect(validateFile(new File([bytes], 'a', { type }))).toBeUndefined()
  expect(validateFile(new File([bytes, 'x'], 'a', { type }))).toMatch(/5 МиБ/)
})
it('отклоняет неподдерживаемый тип', () => {
  expect(validateFile(new File(['x'], 'a.png', { type: 'image/svg+xml' }))).toBeTruthy()
})
