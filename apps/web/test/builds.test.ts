import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { build } from "vite";

// Texto que solo existe en código de lab/ (lab/insignia/Insignia.tsx).
const MARCA_DEL_LAB = "insignia-laboratorio";
const raizWeb = fileURLToPath(new URL("..", import.meta.url));

let salida: string;

async function construir(modo: "producto" | "laboratorio"): Promise<string> {
  const outDir = join(salida, modo);
  await build({ root: raizWeb, mode: modo, logLevel: "silent", build: { outDir, emptyOutDir: true } });
  return outDir;
}

function codigoJs(dir: string): string {
  const assets = join(dir, "assets");
  return readdirSync(assets)
    .filter((f) => f.endsWith(".js"))
    .map((f) => readFileSync(join(assets, f), "utf8"))
    .join("\n");
}

describe("los dos builds", () => {
  let producto: string;
  let laboratorio: string;

  beforeAll(async () => {
    salida = mkdtempSync(join(tmpdir(), "bondi-web-"));
    producto = codigoJs(await construir("producto"));
    laboratorio = codigoJs(await construir("laboratorio"));
  }, 120_000);

  afterAll(() => rmSync(salida, { recursive: true, force: true }));

  it("el bundle del producto no contiene código del laboratorio", () => {
    expect(producto).not.toContain(MARCA_DEL_LAB);
  });

  it("el bundle del laboratorio sí lo contiene", () => {
    expect(laboratorio).toContain(MARCA_DEL_LAB);
  });
});
