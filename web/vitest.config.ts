import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      include: ['src/shared/**', 'src/entities/**', 'src/claims/**'],
      thresholds: { lines: 70, branches: 70 },
    },
  },
});