// Falla si CLAUDE.md pesa más de 8 KB (8192 bytes). Las cronologías van al historial de git.
import { statSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const TOPE_BYTES = 8192;

/** @returns {{ ok: boolean, bytes: number | null, mensaje: string }} */
export function chequearClaudeMd(ruta) {
  let bytes;
  try {
    bytes = statSync(ruta).size;
  } catch {
    return { ok: false, bytes: null, mensaje: `No existe ${ruta}` };
  }
  if (bytes > TOPE_BYTES) {
    return {
      ok: false,
      bytes,
      mensaje: `CLAUDE.md pesa ${bytes} bytes y el tope es ${TOPE_BYTES}. Sacá lo que sobre (cronologías, detalle de specs).`,
    };
  }
  return { ok: true, bytes, mensaje: `CLAUDE.md pesa ${bytes} de ${TOPE_BYTES} bytes.` };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const ruta = resolve(process.argv[2] ?? "CLAUDE.md");
  const resultado = chequearClaudeMd(ruta);
  console.log(resultado.mensaje);
  process.exit(resultado.ok ? 0 : 1);
}
