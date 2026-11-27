import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { describe, expect, it } from "vitest";
import { buscarInfracciones } from "./chequeo-limites.mjs";

function repoCon(archivos) {
  const raiz = mkdtempSync(join(tmpdir(), "limites-"));
  for (const [ruta, contenido] of Object.entries(archivos)) {
    mkdirSync(dirname(join(raiz, ruta)), { recursive: true });
    writeFileSync(join(raiz, ruta), contenido);
  }
  return raiz;
}

describe("buscarInfracciones", () => {
  it("no encuentra nada en un repo limpio", () => {
    const raiz = repoCon({
      "packages/core/src/eta.ts": "export const eta = (a: number) => a * 2;\n",
      "apps/web/playwright.config.ts": 'const ci = process.env["CI"];\n',
    });
    expect(buscarInfracciones(raiz)).toEqual([]);
  });

  it("marca red y DOM en packages/core, pero no en otras partes", () => {
    const raiz = repoCon({
      "packages/core/src/a.ts": 'const r = await fetch("/x");\n',
      "packages/core/src/b.ts": "const el = document.body;\n",
      "apps/web/src/c.ts": 'const r = await fetch("/x"); document.body;\n',
    });
    const infracciones = buscarInfracciones(raiz);
    expect(infracciones).toHaveLength(2);
    expect(infracciones.every((i) => i.startsWith("packages/core/"))).toBe(true);
  });

  it("marca credenciales fuera de services/ en TS y Python, y las permite dentro", () => {
    const raiz = repoCon({
      "apps/web/src/a.ts": "const k = process.env.CABA_CLIENT_SECRET;\n",
      "packages/x/src/b.ts": 'const k = import.meta.env["API_TOKEN"];\n',
      "red/python/red/c.py": 'import os\nk = os.environ.get("CABA_KEY")\n',
      "services/cache/src/d.ts": "const k = process.env.CABA_CLIENT_SECRET;\n",
    });
    const rutas = buscarInfracciones(raiz).map((i) => i.split(":")[0]);
    expect(rutas.sort()).toEqual(["apps/web/src/a.ts", "packages/x/src/b.ts", "red/python/red/c.py"]);
  });

  it("marca el acceso a variables de entorno sin nombre fijo fuera de services/", () => {
    const raiz = repoCon({
      "apps/web/src/a.ts": "const todo = { ...process.env };\n",
      "red/python/red/b.py": "import os\nk = os.environ[nombre]\n",
    });
    expect(buscarInfracciones(raiz)).toHaveLength(2);
  });
});
