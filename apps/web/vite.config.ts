import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const aqui = (ruta: string) => fileURLToPath(new URL(ruta, import.meta.url));

/**
 * Dos builds del mismo commit (ADR 0008), elegidos con el modo de Vite:
 *   vite build --mode producto      -> dist/producto
 *   vite build --mode laboratorio   -> dist/laboratorio
 *
 * El producto nunca importa `lab/`. El único enganche es el alias `@lab-extensiones`:
 * en el laboratorio apunta a `lab/index.ts`; en el producto, a un módulo vacío dentro de `src/`.
 * Así el código de `lab/` no entra al bundle del producto y `src/` no nombra `lab/` en ningún import.
 */
export default defineConfig(({ mode }) => {
  const esLaboratorio = mode === "laboratorio";
  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        "@": aqui("./src"),
        "@lab-extensiones": esLaboratorio ? aqui("./lab/index.ts") : aqui("./src/extensiones-vacias.ts"),
      },
    },
    build: {
      outDir: `dist/${esLaboratorio ? "laboratorio" : "producto"}`,
      emptyOutDir: true,
    },
  };
});
