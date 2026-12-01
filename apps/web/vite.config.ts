import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwind from "@tailwindcss/vite";
import appPackage from "./package.json" with { type: "json" };

export default defineConfig({
  plugins: [react(), tailwind()],
  define: { __APP_VERSION__: JSON.stringify(appPackage.version) },
  server: {
    host: "127.0.0.1",
    port: Number(process.env.CASE_STUDIO_WEB_PORT ?? 5173),
    strictPort: true,
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${Number(process.env.CASE_STUDIO_API_PORT ?? 4317)}`,
        changeOrigin: true,
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (
            /\/(phone-profiles|case-templates|case-configurations)\//.test(id) ||
            /\/config-schema\/(src|dist)\/data\//.test(id)
          )
            return "reference-library";
          if (id.includes("/packages/config-schema/") || id.includes("/node_modules/ajv/")) {
            return "contract-validation";
          }
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    // The export compatibility test runs the Python planner alongside the DOM suites.
    maxWorkers: 2,
    testTimeout: 15000,
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
