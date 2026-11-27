import { defineConfig } from "vitest/config";

// Los E2E de Playwright usan la extensión .spec.ts y los corre Playwright, no Vitest.
export default defineConfig({
  test: {
    include: [
      "packages/**/*.test.ts",
      "services/**/*.test.ts",
      "apps/**/*.test.{ts,tsx}",
      "scripts/**/*.test.mjs",
    ],
    exclude: ["**/node_modules/**", "**/dist/**"],
  },
});
