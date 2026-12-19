import { defineConfig } from 'vite'

export default defineConfig({
  base: '/static/shared/dist/',
  build: {
    outDir: '../static/shared/dist',
    emptyOutDir: true,
    manifest: 'manifest.json',
    rollupOptions: { input: 'src/main.tsx' }
  }
})
