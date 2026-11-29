import { defineConfig, mergeConfig } from "vitest/config"

import viteConfig from "./vite.config.ts"

// Kiểm thử giao diện: jsdom + Testing Library. Chạy: npm test
export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      environment: "jsdom",
      setupFiles: ["./src/test/setup.ts"],
      include: ["src/**/*.test.{ts,tsx}"],
      css: false,
      restoreMocks: true,
    },
  })
)
