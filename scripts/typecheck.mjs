// Corre tsc --noEmit en cada workspace que tenga tsconfig.json y archivos TypeScript.
// tsc falla (TS18003) en un proyecto sin archivos de entrada, así que los workspaces
// todavía vacíos se saltean explícitamente.
import { spawnSync } from "node:child_process";
import { existsSync, readdirSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";

const require = createRequire(import.meta.url);
const tsc = require.resolve("typescript/bin/tsc");
const RAICES = ["packages", "apps", "services"];

function tieneTypeScript(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (e.name === "node_modules" || e.name === "dist") continue;
    const ruta = join(dir, e.name);
    if (e.isDirectory() ? tieneTypeScript(ruta) : /\.tsx?$/.test(e.name)) return true;
  }
  return false;
}

let fallo = false;
for (const raiz of RAICES) {
  if (!existsSync(raiz)) continue;
  for (const e of readdirSync(raiz, { withFileTypes: true })) {
    if (!e.isDirectory()) continue;
    const dir = join(raiz, e.name);
    if (!existsSync(join(dir, "tsconfig.json"))) continue;
    if (!tieneTypeScript(dir)) {
      console.log(`typecheck: ${dir} sin archivos TypeScript, se saltea`);
      continue;
    }
    console.log(`typecheck: ${dir}`);
    const r = spawnSync(process.execPath, [tsc, "-p", dir, "--noEmit"], { stdio: "inherit" });
    if (r.status !== 0) fallo = true;
  }
}
process.exit(fallo ? 1 : 0);
