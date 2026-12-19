import { defineConfig } from 'vite'

export default defineConfig({
  base: '/static/shared/dist/',
  resolve: { dedupe: ['react', 'react-dom'] },
  oxc: { jsx: { runtime: 'automatic' } },
  build: {
    outDir: '../static/shared/dist',
    emptyOutDir: true,
    manifest: 'manifest.json',
    rollupOptions: { input: ['src/main.tsx', 'src/messages.tsx'] }
  }
})
