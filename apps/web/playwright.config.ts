import { defineConfig, devices } from "@playwright/test";

const enCI = Boolean(process.env["CI"]);

// Todo test corre en Chromium de escritorio, salvo los etiquetados @mobile,
// que corren solo en WebKit con perfil de iPhone.
export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.spec.ts",
  fullyParallel: true,
  forbidOnly: enCI,
  retries: enCI ? 1 : 0,
  reporter: enCI ? [["github"], ["html", { open: "never" }]] : "list",
  projects: [
    {
      name: "chromium-escritorio",
      use: { ...devices["Desktop Chrome"] },
      grepInvert: /@mobile/,
    },
    {
      name: "webkit-iphone",
      use: { ...devices["iPhone 14"] },
      grep: /@mobile/,
    },
  ],
});
