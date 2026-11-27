// Límites que dependency-cruiser no puede ver (no son imports):
//  1. packages/core no usa red ni DOM (fetch, XMLHttpRequest, WebSocket, document, window...).
//  2. Nada fuera de services/ lee variables de entorno de credenciales.
// Se corre con `npm run limites`, junto con dependency-cruiser.
import { readdirSync, readFileSync } from "node:fs";
import { extname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const EXTENSIONES = new Set([".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py"]);
const IGNORAR = new Set(["node_modules", ".git", "dist", ".venv", "venv", "__pycache__", "test-results", "playwright-report"]);

const PROHIBIDO_EN_CORE = [
  [/\bfetch\s*\(/, "fetch"],
  [/\bXMLHttpRequest\b/, "XMLHttpRequest"],
  [/\bWebSocket\b/, "WebSocket"],
  [/\bEventSource\b/, "EventSource"],
  [/\bsendBeacon\b/, "sendBeacon"],
  [/\bdocument\./, "document (DOM)"],
  [/\bwindow\./, "window (DOM)"],
  [/\blocalStorage\b/, "localStorage (DOM)"],
];

const NOMBRE_DE_CREDENCIAL = /KEY|TOKEN|SECRET|PASSW|CRED|CLIENT_ID|AUTH|CABA/i;
// Accesos a variables de entorno con nombre literal; el nombre queda en el grupo que matchea.
const ACCESOS_ENV = [
  /(?:process\.env|import\.meta\.env)\.([A-Za-z_]\w*)/g,
  /(?:process\.env|import\.meta\.env)\[\s*["'`]([^"'`]+)["'`]\s*\]/g,
  /os\.environ(?:\.get)?\s*[[(]\s*["']([^"']+)["']/g,
  /os\.getenv\(\s*["']([^"']+)["']/g,
];
// Acceso sin nombre literal: no se puede saber qué variable se lee.
const ACCESOS_ENV_DINAMICOS = [
  /(?:process\.env|import\.meta\.env)\s*\[\s*[^\s"'`\]]/,
  /(?:process\.env|import\.meta\.env)(?![\w.[])/,
  /os\.environ(?![\w.[])/,
  /os\.environ\s*\[\s*[^\s"']/,
  /os\.(?:environ\.get|getenv)\(\s*[^\s"']/,
];

function* archivos(dir) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (IGNORAR.has(e.name)) continue;
    const ruta = join(dir, e.name);
    if (e.isDirectory()) yield* archivos(ruta);
    else if (EXTENSIONES.has(extname(e.name))) yield ruta;
  }
}

/** @returns {string[]} una línea por infracción, con ruta relativa y número de línea */
export function buscarInfracciones(raiz) {
  const infracciones = [];
  for (const ruta of archivos(raiz)) {
    const rel = relative(raiz, ruta).split(sep).join("/");
    if (rel.startsWith("scripts/") || rel.startsWith("docs/")) continue;
    const lineas = readFileSync(ruta, "utf8").split(/\r?\n/);
    const enCore = rel.startsWith("packages/core/");
    const enServices = rel.startsWith("services/");

    lineas.forEach((linea, i) => {
      const donde = `${rel}:${i + 1}`;
      if (enCore) {
        for (const [patron, nombre] of PROHIBIDO_EN_CORE) {
          if (patron.test(linea)) infracciones.push(`${donde}: packages/core no puede usar ${nombre}`);
        }
      }
      if (enServices) return;
      for (const patron of ACCESOS_ENV) {
        for (const m of linea.matchAll(patron)) {
          if (NOMBRE_DE_CREDENCIAL.test(m[1] ?? "")) {
            infracciones.push(`${donde}: lee la variable de credencial ${m[1]} fuera de services/`);
          }
        }
      }
      if (ACCESOS_ENV_DINAMICOS.some((p) => p.test(linea))) {
        infracciones.push(`${donde}: acceso a variables de entorno sin nombre fijo fuera de services/`);
      }
    });
  }
  return infracciones;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const infracciones = buscarInfracciones(resolve(process.argv[2] ?? "."));
  if (infracciones.length > 0) {
    console.error(infracciones.join("\n"));
    process.exit(1);
  }
  console.log("Límites de fuentes: sin infracciones.");
}
