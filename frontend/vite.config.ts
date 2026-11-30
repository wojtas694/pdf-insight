import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// GitHub Pages serwuje aplikację pod https://<user>.github.io/<repo>/,
// więc w buildzie produkcyjnym wszystkie ścieżki muszą zaczynać się od /<repo>/.
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/pdf-insight/' : '/',
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
}))
