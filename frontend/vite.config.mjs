import { defineConfig } from "vite"

export default defineConfig({
  base: "/static/shared/dist/",
  esbuild: { jsx: "automatic" },
  resolve: { dedupe: ["react", "react-dom"] },
  build: {
    outDir: "../static/shared/dist",
    emptyOutDir: true,
    manifest: "manifest.json",
    rollupOptions: { input: "src/messages.tsx" }
  }
})
