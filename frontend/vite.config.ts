import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
export default defineConfig({
  plugins: [react(), tailwind()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("node_modules"))
            return /recharts|d3-|victory|redux|immer|reselect/.test(id)
              ? "charts"
              : "vendor";
        },
      },
    },
  },
  server: {
    host: "127.0.0.1",
    proxy: Object.fromEntries(
      ["/api", "/health", "/docs", "/openapi.json"].map((k) => [
        k,
        "http://127.0.0.1:8000",
      ]),
    ),
  },
  test: { environment: "jsdom", include: ["src/**/*.test.tsx"] },
});
