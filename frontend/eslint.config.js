import js from '@eslint/js'
import { defineConfig, globalIgnores } from 'eslint/config'
import globals from 'globals'
import hooks from 'eslint-plugin-react-hooks'
import ts from 'typescript-eslint'

export default defineConfig(globalIgnores(['dist', 'coverage']), {
  files: ['**/*.{ts,tsx}'],
  extends: [js.configs.recommended, ts.configs.recommended, hooks.configs.flat.recommended],
  languageOptions: { globals: globals.browser },
})
