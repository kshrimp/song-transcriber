import { defineConfig } from "vite";

export default defineConfig({
  server: { proxy: { "/api": "http://localhost:8000" } },
  optimizeDeps: { exclude: ["verovio"] },
  // Verovio (lazy-loaded) is one large WASM chunk by design.
  build: { target: "es2022", chunkSizeWarningLimit: 10_000 },
});
